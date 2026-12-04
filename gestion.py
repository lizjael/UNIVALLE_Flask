import hmac
import secrets
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, session, url_for

from academico import Conflicto, EscrituraIncierta, guardar, leer
from db import MODES, NODES

bp = Blueprint('gestion', __name__, url_prefix='/gestion')


@dataclass(frozen=True)
class Campo:
    clave: str
    nombre: str
    tipo: str = 'text'
    maximo: int | None = None
    minimo: int | None = None
    paso: str | None = None


ETIQUETAS = {
    'estudiantes': ('Estudiantes', 'estudiante', 'ID estudiante'),
    'inscripciones': ('Inscripciones', 'inscripción', 'ID inscripción'),
    'calificaciones': ('Calificaciones', 'calificación', 'ID inscripción'),
}
CAMPOS = {
    'estudiantes': (
        ('Datos académicos', (
            Campo('codigo', 'Código', maximo=20),
            Campo('nombre', 'Nombre', maximo=50),
            Campo('apellido', 'Apellido', maximo=50),
            Campo('carrera', 'Carrera', maximo=60),
            Campo('semestre', 'Semestre', 'number', minimo=1),
        )),
        ('Contacto · Cochabamba', (
            Campo('ci', 'CI', maximo=20),
            Campo('direccion', 'Dirección', maximo=100),
            Campo('telefono', 'Teléfono', 'tel', maximo=20),
            Campo('correo_personal', 'Correo personal', 'email', maximo=100),
        )),
        ('Finanzas · La Paz', (
            Campo('tipo_beca', 'Tipo de beca', maximo=30),
            Campo('estado_solvencia', 'Estado de solvencia', maximo=20),
        )),
    ),
    'inscripciones': (('', (
        Campo('id_estudiante', 'ID estudiante', 'number', maximo=3999, minimo=1000),
        Campo('asignatura', 'Asignatura', maximo=80),
        Campo('gestion', 'Gestión', maximo=10),
    )),),
    'calificaciones': (('', (Campo('nota', 'Nota', 'number', maximo=100, minimo=0, paso='0.01'),)),),
}


def id_en_campus(ident, node):
    return node in NODES and node * 1000 <= ident < (node + 1) * 1000


def valores_formulario(entidad, node, form):
    valores = {}
    for _, grupo in CAMPOS[entidad]:
        for campo in grupo:
            valor = form.get(campo.clave, '').strip()
            if campo.tipo == 'number':
                try:
                    dato = Decimal(valor) if campo.paso else int(valor)
                    maximo = campo.maximo if campo.maximo is not None else 2147483647
                    if not campo.minimo <= dato <= maximo or (campo.paso and dato != dato.quantize(Decimal(campo.paso))):
                        raise ValueError()
                except (InvalidOperation, ValueError):
                    raise Conflicto(f'{campo.nombre} tiene un valor fuera del rango o formato permitido.') from None
                valores[campo.clave] = dato
            else:
                if not 1 <= len(valor) <= campo.maximo:
                    raise Conflicto(f'{campo.nombre} debe contener entre 1 y {campo.maximo} caracteres.')
                valores[campo.clave] = valor

    if entidad == 'estudiantes':
        valores['id_campus'] = node
    if entidad == 'inscripciones' and not id_en_campus(valores['id_estudiante'], node):
        raise Conflicto('El ID del estudiante debe pertenecer al campus de la inscripción.')
    return valores


@bp.route('/<entidad>/nuevo', methods=['GET', 'POST'], defaults={'accion': 'crear'})
@bp.route('/<entidad>/<int:node>/<int:ident>/editar', methods=['GET', 'POST'], defaults={'accion': 'editar'})
@bp.route('/<entidad>/<int:node>/<int:ident>/eliminar', methods=['GET', 'POST'], defaults={'accion': 'eliminar'})
def formulario(entidad, accion, node=None, ident=None):
    if entidad not in ETIQUETAS:
        abort(404)
    mode = request.args.get('mode', 'het')
    if mode not in MODES:
        abort(400)
    if accion != 'crear' and not id_en_campus(ident, node):
        abort(404)
    volver = url_for('index', mode=mode, _anchor=entidad)
    datos = {}
    error = None
    status = 200
    if request.method == 'POST':
        csrf = session.get('csrf')
        if not csrf or not hmac.compare_digest(csrf.encode('utf-8'), request.form.get('csrf', '').encode('utf-8')):
            abort(403)
        datos = request.form
        if accion == 'crear':
            node = datos.get('node', type=int)
            ident = datos.get('id', type=int)
        try:
            if ident is None or not id_en_campus(ident, node):
                raise Conflicto('El ID debe pertenecer al rango del campus seleccionado.')
            valores = None if accion == 'eliminar' else valores_formulario(entidad, node, datos)
        except Conflicto as exc:
            error, status = str(exc), 400
        else:
            try:
                guardar(entidad, accion, mode, node, ident, valores)
            except Conflicto as exc:
                error, status = str(exc), 409
            except EscrituraIncierta as exc:
                current_app.logger.exception('Estado incierto de estudiante %s en %s/%s', ident, mode, node)
                error, status = str(exc), 503
            except Exception:
                current_app.logger.exception('Error en %s %s en %s/%s', accion, entidad, mode, node)
                error, status = 'La operación no pudo confirmarse. Revisa el estado del registro y los permisos del campus.', 503
            else:
                resultado = {'crear': 'Alta', 'editar': 'Edición', 'eliminar': 'Eliminación'}[accion]
                flash(f'{resultado} confirmada para {ETIQUETAS[entidad][1]} {ident} en {NODES[node][0]}.', 'ok')
                return redirect(url_for('index', mode=mode, _anchor='mensajes'))
    else:
        session.setdefault('csrf', secrets.token_hex(32))
        if accion != 'crear':
            try:
                datos = leer(entidad, mode, node, ident)
            except Exception:
                current_app.logger.exception('Error al leer %s %s en %s/%s', entidad, ident, mode, node)
                flash('El registro no pudo leerse. Revisa la disponibilidad de sus fragmentos.', 'error')
                return redirect(volver)
            if datos is None:
                abort(404)

    return render_template(
        'gestion.html', entidad=entidad, etiquetas=ETIQUETAS[entidad], campos=CAMPOS[entidad],
        accion=accion, nodes=NODES, node=node, ident=ident, datos=datos,
        mode=mode, escenario=MODES[mode], volver=volver, error=error,
    ), status
