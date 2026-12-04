from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from threading import Lock

from db import MODES, connection, engine, fetch
from integrity import ACA, CAL, CONTACT, FIN, INS


class Conflicto(ValueError):
    pass


class EscrituraIncierta(RuntimeError):
    pass


@dataclass(frozen=True)
class Fragmento:
    tabla: str
    columnas: tuple[str, ...]

    @property
    def clave(self):
        return self.columnas[0]


ACADEMICO = Fragmento('estudiante_academico', ACA)
CONTACTO = Fragmento('estudiante_contacto', CONTACT)
FINANZAS = Fragmento('estudiante_financiero', FIN)
INSCRIPCION = Fragmento('inscripcion', INS)
CALIFICACION = Fragmento('calificacion', CAL)
ENTIDADES = {'estudiantes': ACADEMICO, 'inscripciones': INSCRIPCION, 'calificaciones': CALIFICACION}
BLOQUEOS_ESTUDIANTE = {mode: Lock() for mode in MODES}


class FragmentosNodo:
    def __init__(self, cn, mode, node):
        self.cn = cn
        self.postgres = engine(mode, node) == 'PostgreSQL'
        self.schema = 'public' if self.postgres else 'dbo'
        self.param = '%s' if self.postgres else '?'

    def buscar(self, fragmento, ident, *, bloquear=False, columna=None):
        columna = columna or fragmento.clave
        hint = ' WITH (UPDLOCK, HOLDLOCK)' if bloquear and not self.postgres else ''
        lock = ' FOR UPDATE' if bloquear and self.postgres else ''
        return fetch(
            self.cn,
            f'SELECT {", ".join(fragmento.columnas)} FROM {self.schema}.{fragmento.tabla}'
            f'{hint} WHERE {columna} = {self.param}{lock}',
            (ident,),
        )

    def registro(self, fragmento, ident, *, bloquear=False):
        filas = self.buscar(fragmento, ident, bloquear=bloquear)
        return filas[0] if filas else None

    def guardar(self, fragmento, ident, anterior, valores):
        tabla = f'{self.schema}.{fragmento.tabla}'
        condicion = f'{fragmento.clave} = {self.param}'
        if valores is None:
            sql = f'DELETE FROM {tabla} WHERE {condicion}'
            params = (ident,)
        elif anterior is None:
            columnas = ', '.join(fragmento.columnas)
            marcas = ', '.join([self.param] * len(fragmento.columnas))
            sql = f'INSERT INTO {tabla} ({columnas}) VALUES ({marcas})'
            params = (ident, *(valores[c] for c in fragmento.columnas[1:]))
        else:
            columnas = fragmento.columnas[1:]
            cambios = ', '.join(f'{c} = {self.param}' for c in columnas)
            sql = f'UPDATE {tabla} SET {cambios} WHERE {condicion}'
            params = (*(valores[c] for c in columnas), ident)
        cur = self.cn.cursor()
        try:
            cur.execute(sql, params)
        finally:
            cur.close()


def fragmentos_estudiante(node):
    return ((node, ACADEMICO), (1, CONTACTO), (2, FINANZAS))


def leer(entidad, mode, node, ident):
    partes = fragmentos_estudiante(node) if entidad == 'estudiantes' else ((node, ENTIDADES[entidad]),)
    registro = {}
    for sede, fragmento in partes:
        with connection(mode, sede) as cn:
            fila = FragmentosNodo(cn, mode, sede).registro(fragmento, ident)
        if fila is None and not registro:
            return None
        if fila is not None:
            registro.update(fila)
    return registro


def validar_existencia(accion, fila):
    if accion == 'crear' and fila is not None:
        raise Conflicto('Ya existe un registro con ese ID en el campus.')
    if accion != 'crear' and fila is None:
        raise Conflicto('El registro ya no existe en el campus.')


def guardar_local(entidad, accion, mode, node, ident, valores):
    fragmento = ENTIDADES[entidad]
    with connection(mode, node, write=True) as cn:
        destino = FragmentosNodo(cn, mode, node)
        if entidad == 'inscripciones' and valores is not None:
            if destino.registro(ACADEMICO, valores['id_estudiante'], bloquear=True) is None:
                raise Conflicto('El estudiante debe existir en el campus de la inscripción.')
        if entidad == 'calificaciones' and valores is not None:
            if destino.registro(INSCRIPCION, ident, bloquear=True) is None:
                raise Conflicto('La inscripción debe existir en el campus de la calificación.')

        anterior = destino.registro(fragmento, ident, bloquear=True)
        validar_existencia(accion, anterior)
        if entidad == 'inscripciones' and accion == 'eliminar':
            if destino.registro(CALIFICACION, ident) is not None:
                raise Conflicto('Elimina la calificación antes de eliminar su inscripción.')
        destino.guardar(fragmento, ident, anterior, valores)


@dataclass
class Cambio:
    node: int
    fragmento: Fragmento
    anterior: dict | None
    siguiente: dict | None


@contextmanager
def sesion_estudiante(mode, node, confirmacion):
    with connection(mode, node, write=True) as cn:
        yield FragmentosNodo(cn, mode, node)
        confirmacion['iniciada'] = True


def reconciliar_estudiante(mode, ident, cambios):
    # Una caída durante commit puede haber confirmado incluso el nodo que informó el error.
    with ExitStack() as stack:
        sesiones = {}
        restaurar = []
        coinciden = []
        for cambio in cambios:
            if cambio.node not in sesiones:
                cn = stack.enter_context(connection(mode, cambio.node, write=True))
                sesiones[cambio.node] = FragmentosNodo(cn, mode, cambio.node)
            destino = sesiones[cambio.node]
            actual = destino.registro(cambio.fragmento, ident, bloquear=True)
            coinciden.append(actual == cambio.siguiente)
            if actual == cambio.anterior:
                continue
            if actual != cambio.siguiente:
                raise EscrituraIncierta('Un fragmento cambió durante la operación.')
            restaurar.append((destino, cambio, actual))
        if all(coinciden):
            return True
        for destino, cambio, actual in reversed(restaurar):
            destino.guardar(cambio.fragmento, ident, actual, cambio.anterior)
    return False


def guardar_estudiante(accion, mode, node, ident, valores):
    cambios = []
    confirmacion = {'iniciada': False}
    with BLOQUEOS_ESTUDIANTE[mode]:
        try:
            with ExitStack() as stack:
                sesiones = {}
                # El campus se abre primero para confirmar su transacción al final.
                for sede, fragmento in fragmentos_estudiante(node):
                    if sede not in sesiones:
                        sesiones[sede] = stack.enter_context(sesion_estudiante(mode, sede, confirmacion))
                    destino = sesiones[sede]
                    anterior = destino.registro(fragmento, ident, bloquear=True)
                    if fragmento == ACADEMICO:
                        validar_existencia(accion, anterior)
                        if accion == 'eliminar' and destino.buscar(INSCRIPCION, ident, columna='id_estudiante'):
                            raise Conflicto('Elimina las inscripciones antes de eliminar al estudiante.')
                    elif accion == 'crear' and anterior is not None:
                        raise Conflicto('El ID ya está presente en un fragmento administrativo.')
                    if anterior is not None or valores is not None:
                        destino.guardar(fragmento, ident, anterior, valores)
                    siguiente = destino.registro(fragmento, ident)
                    cambios.append(Cambio(sede, fragmento, anterior, siguiente))
        except Exception as error:
            if not confirmacion['iniciada']:
                raise
            try:
                confirmado = reconciliar_estudiante(mode, ident, cambios)
            except Exception as revision:
                raise EscrituraIncierta('Revisa los fragmentos académico, de contacto y financiero antes de reintentar.') from revision
            if not confirmado:
                raise Conflicto('La confirmación falló. Se restablecieron los datos anteriores del estudiante.') from error


def guardar(entidad, accion, mode, node, ident, valores):
    if entidad == 'estudiantes':
        guardar_estudiante(accion, mode, node, ident, valores)
    else:
        guardar_local(entidad, accion, mode, node, ident, valores)
