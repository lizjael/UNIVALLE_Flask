import os
import re
import sqlite3
import tempfile
import unittest
from contextlib import closing, contextmanager
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from db import engine


SCHEMA = '''
CREATE TABLE campus (id_campus INTEGER PRIMARY KEY, nombre TEXT);
CREATE TABLE estudiante_academico (id_estudiante INTEGER PRIMARY KEY, codigo TEXT, nombre TEXT,
    apellido TEXT, carrera TEXT, semestre INTEGER, id_campus INTEGER REFERENCES campus(id_campus));
CREATE TABLE inscripcion (id_inscripcion INTEGER PRIMARY KEY, id_estudiante INTEGER REFERENCES estudiante_academico(id_estudiante),
    asignatura TEXT, gestion TEXT);
CREATE TABLE calificacion (id_inscripcion INTEGER PRIMARY KEY REFERENCES inscripcion(id_inscripcion), nota NUMERIC);
INSERT INTO campus VALUES (1, 'Cochabamba'), (2, 'La Paz'), (3, 'Santa Cruz');
'''
VERTICAL = {
    1: '''CREATE TABLE estudiante_contacto (id_estudiante INTEGER PRIMARY KEY, ci TEXT, direccion TEXT, telefono TEXT, correo_personal TEXT);
          CREATE TABLE estudiante_administrativo (id_estudiante INTEGER PRIMARY KEY, ci TEXT, direccion TEXT,
              telefono TEXT, correo_personal TEXT, tipo_beca TEXT, estado_solvencia TEXT);''',
    2: 'CREATE TABLE estudiante_financiero (id_estudiante INTEGER PRIMARY KEY, tipo_beca TEXT, estado_solvencia TEXT);',
}
ESTUDIANTE = dict(node=3, id=3010, codigo='S010', nombre='Inés', apellido='Rojas', carrera='Sistemas', semestre=3,
                  ci='F3010', direccion='Calle 1', telefono='0000', correo_personal='ines@example.com',
                  tipo_beca='Ninguna', estado_solvencia='Solvente')


class CursorPrueba(sqlite3.Cursor):
    def execute(self, sql, params=()):
        sql = re.sub(r'\b(?:dbo|public)\.', '', sql)
        sql = sql.replace(' WITH (UPDLOCK, HOLDLOCK)', '').replace(' FOR UPDATE', '').replace('%s', '?')
        if 'INFORMATION_SCHEMA.COLUMNS' in sql:
            sql = 'SELECT name AS column_name FROM pragma_table_info(?)'
        return super().execute(sql, tuple(str(value) if isinstance(value, Decimal) else value for value in params))


class ConexionPrueba(sqlite3.Connection):
    def cursor(self):
        return super().cursor(factory=CursorPrueba)


class GestionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.dict(os.environ, {'APP_SECRET': 'gestion-pruebas-locales'}):
            import app
        cls.modulo = app
        cls.client = app.app.test_client()

    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.paths = {(mode, node): root / f'{mode}-{node}.db' for mode in ('hom', 'het') for node in (1, 2, 3)}
        for (mode, node) in self.paths:
            with self.connect(mode, node, write=True) as cn:
                cn.executescript(SCHEMA + VERTICAL.get(node, ''))
        self.fallo = {}
        self.enterContext(patch('academico.connection', self.connect))
        self.enterContext(patch('app.connection', self.connect))
        self.enterContext(patch('app.query', self.central))

    @contextmanager
    def connect(self, mode, node, write=False):
        with closing(sqlite3.connect(self.paths[mode, node], factory=ConexionPrueba)) as cn:
            cn.execute('PRAGMA foreign_keys=ON')
            try:
                yield cn
                if write:
                    fallo = getattr(self, 'fallo', {}).pop(node, None)
                    if fallo == 'antes':
                        raise OSError('Se interrumpió el commit')
                    cn.commit()
                    if fallo == 'despues':
                        raise OSError('Se perdió la respuesta del commit')
            except Exception:
                cn.rollback()
                raise

    def central(self, mode, node, sql):
        self.assertEqual(engine(mode, node), 'SQL Server')
        estados = [self.modulo.read_node(mode, n) for n in (1, 2, 3)]
        g = {k: [dict(r, nodo_origen=s['node']) for s in estados for r in s['data'][k]] for k in self.modulo.TABLES}
        contacto = {r['id_estudiante']: r for r in estados[0]['extra']['contact']}
        finanzas = {r['id_estudiante']: r for r in estados[1]['extra']['finance']}
        g['vertical'] = [dict(contacto[k], **finanzas[k]) for k in contacto.keys() & finanzas.keys()]
        admin = {r['id_estudiante']: r for r in g['vertical']}
        g['full'] = [dict(r, **admin[r['id_estudiante']]) for r in g['academic'] if r['id_estudiante'] in admin]
        return next(g[k] for k, v in self.modulo.VIEWS.items() if sql.endswith('.' + v))

    def enviar(self, ruta, mode, datos=None):
        url = f'/gestion/{ruta}?mode={mode}'
        self.assertEqual(self.client.get(url).status_code, 200)
        with self.client.session_transaction() as sesion:
            csrf = sesion['csrf']
        return self.client.post(url, data=dict(datos or {}, csrf=csrf))

    def filas(self, mode, node, tabla):
        with self.connect(mode, node) as cn:
            return cn.execute(f'SELECT * FROM {tabla}').fetchall()

    def test_crud_de_los_tres_registros_en_ambos_escenarios(self):
        for mode in ('hom', 'het'):
            with self.subTest(mode=mode):
                self.assertEqual(self.enviar('estudiantes/nuevo', mode, ESTUDIANTE).status_code, 302)
                cambiados = dict(ESTUDIANTE, nombre='Ana', direccion='Calle 2', tipo_beca='Parcial')
                self.assertEqual(self.enviar('estudiantes/3/3010/editar', mode, cambiados).status_code, 302)
                self.assertEqual(self.filas(mode, 3, 'estudiante_academico')[0][2], 'Ana')
                self.assertEqual(self.filas(mode, 1, 'estudiante_contacto')[0][2], 'Calle 2')
                self.assertEqual(self.filas(mode, 2, 'estudiante_financiero')[0][1], 'Parcial')
                inscripcion = dict(node=3, id=3011, id_estudiante=3010, asignatura='BD III', gestion='2026-2')
                self.assertEqual(self.enviar('inscripciones/nuevo', mode, inscripcion).status_code, 302)
                inscripcion['asignatura'] = 'BD Distribuidas'
                self.assertEqual(self.enviar('inscripciones/3/3011/editar', mode, inscripcion).status_code, 302)
                self.assertEqual(self.enviar('calificaciones/nuevo', mode, dict(node=3, id=3011, nota='80.25')).status_code, 302)
                self.assertEqual(self.enviar('calificaciones/3/3011/editar', mode, dict(nota='95.50')).status_code, 302)
                pagina = self.client.get(f'/?mode={mode}').get_data(as_text=True)
                self.assertIn('Disyunción vertical: atributos compartidos', pagina)
                self.assertIn('BD Distribuidas', pagina)
                self.assertIn('95.5', pagina)
                self.assertEqual(self.enviar('inscripciones/3/3011/eliminar', mode).status_code, 409)
                self.assertEqual(self.enviar('estudiantes/3/3010/eliminar', mode).status_code, 409)
                for ruta in ('calificaciones/3/3011/eliminar', 'inscripciones/3/3011/eliminar', 'estudiantes/3/3010/eliminar'):
                    self.assertEqual(self.enviar(ruta, mode).status_code, 302)
                for node, tabla in ((1, 'estudiante_contacto'), (2, 'estudiante_financiero'), (3, 'estudiante_academico'), (3, 'inscripcion'), (3, 'calificacion')):
                    self.assertEqual(self.filas(mode, node, tabla), [])

    def test_restauracion_al_fallar_una_confirmacion(self):
        self.fallo[1] = 'antes'
        respuesta = self.enviar('estudiantes/nuevo', 'het', ESTUDIANTE)
        self.assertEqual(respuesta.status_code, 409)
        self.assertIn('Se restablecieron', respuesta.get_data(as_text=True))
        for node, tabla in ((1, 'estudiante_contacto'), (2, 'estudiante_financiero'), (3, 'estudiante_academico')):
            self.assertEqual(self.filas('het', node, tabla), [])

    def test_confirmacion_real_con_respuesta_perdida(self):
        self.fallo[3] = 'despues'
        self.assertEqual(self.enviar('estudiantes/nuevo', 'het', ESTUDIANTE).status_code, 302)
        self.assertEqual(len(self.filas('het', 3, 'estudiante_academico')), 1)

    def test_campus_comparte_transaccion_con_su_fragmento_vertical(self):
        for node, tabla in ((1, 'estudiante_contacto'), (2, 'estudiante_financiero')):
            ident = node * 1000 + 10
            with self.subTest(node=node):
                datos = dict(ESTUDIANTE, node=node, id=ident, codigo=str(ident), ci=str(ident))
                self.assertEqual(self.enviar('estudiantes/nuevo', 'hom', datos).status_code, 302)
                self.assertEqual(len(self.filas('hom', node, tabla)), 1)
                self.assertEqual(self.enviar(f'estudiantes/{node}/{ident}/eliminar', 'hom').status_code, 302)
                self.assertEqual(self.filas('hom', node, tabla), [])

    def test_validaciones_y_csrf(self):
        self.assertEqual(self.client.post('/gestion/calificaciones/nuevo', data={'csrf': 'á'}).status_code, 403)
        self.assertEqual(self.enviar('estudiantes/nuevo', 'het', dict(ESTUDIANTE, id=2010)).status_code, 400)
        self.assertEqual(self.enviar('calificaciones/nuevo', 'het', dict(node=3, id=3011, nota='100.01')).status_code, 400)
        self.assertEqual(self.enviar('calificaciones/nuevo', 'het', dict(node=3, id=3011, nota='90')).status_code, 409)
