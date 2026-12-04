from collections import Counter

ACA = ('id_estudiante', 'codigo', 'nombre', 'apellido', 'carrera', 'semestre', 'id_campus')
CONTACT = ('id_estudiante', 'ci', 'direccion', 'telefono', 'correo_personal')
FIN = ('id_estudiante', 'tipo_beca', 'estado_solvencia')
ADMIN = CONTACT + FIN[1:]
FULL = ACA + ADMIN[1:]
INS = ('id_inscripcion', 'id_estudiante', 'asignatura', 'gestion')
CAL = ('id_inscripcion', 'nota')
CAMP = ('id_campus', 'nombre')
EXPECTED = {n * 1000 + i for n in (1, 2, 3) for i in range(1, 6)}


def bag(rows, cols):
    return Counter(tuple(r[k] for k in cols) for r in rows)


def duplicate_ids(rows, key):
    return sorted(ident for ident, count in Counter(r[key] for r in rows).items() if count > 1)


def key_completeness(vista, fisico, key):
    cols = (key, 'nodo_origen')
    vista, fisico = bag(vista, cols), bag(fisico, cols)
    faltan, sobran = fisico - vista, vista - fisico
    return not faltan and not sobran, (
        f'Filas físicas: {fisico.total()}. Filas en vista: {vista.total()}. '
        f'Faltantes en vista: {faltan.total()}. Filas de más: {sobran.total()}.'
    )


def check_groups(g, local, contact, finance, reference, contact_columns=None, finance_columns=None):
    a, i, c, rep, vertical, full = (g[k] for k in ('academic', 'enroll', 'grades', 'replicas', 'vertical', 'full'))
    ids = {r['id_estudiante'] for r in a}
    insids = {r['id_inscripcion'] for r in i}
    pairs = {(r['id_estudiante'], r['nodo_origen']) for r in a}
    ipairs = {(r['id_inscripcion'], r['nodo_origen']) for r in i}
    physical = {
        k: [dict(r, nodo_origen=n) for n, data in local.items() for r in data[k]]
        for k in ('academic', 'enroll', 'grades', 'replicas')
    }

    def same(k, cols):
        cols = cols + ('nodo_origen',)
        return bag(g[k], cols) == bag(physical[k], cols)

    cm = {r['id_estudiante']: r for r in contact}
    fm = {r['id_estudiante']: r for r in finance}
    cid, fid = set(cm), set(fm)
    academic_ids = {r['id_estudiante'] for r in physical['academic']}
    expected_vertical = [dict(cm[k], **{x: fm[k][x] for x in FIN[1:]}) for k in cid & fid]
    vm = {r['id_estudiante']: r for r in expected_vertical}
    expected_full = [dict(r, **{x: vm[r['id_estudiante']][x] for x in ADMIN[1:]}) for r in a if r['id_estudiante'] in vm]

    completeness = [
        (label, *key_completeness(g[key], physical[key], id_col))
        for key, id_col, label in (
            ('academic', 'id_estudiante', 'Estudiantes académicos'),
            ('enroll', 'id_inscripcion', 'Inscripciones'),
            ('grades', 'id_inscripcion', 'Calificaciones registradas'),
        )
    ]
    contact_duplicates = duplicate_ids(contact, 'id_estudiante')
    finance_duplicates = duplicate_ids(finance, 'id_estudiante')
    completeness.extend([
        ('Completitud vertical: correspondencia de claves',
         cid == fid == academic_ids and not contact_duplicates and not finance_duplicates,
         f'Sin contacto: {sorted(academic_ids - cid)}. Sin finanzas: {sorted(academic_ids - fid)}. '
         f'Administrativos sin académico: {sorted((cid | fid) - academic_ids)}. '
         f'Duplicados en contacto: {contact_duplicates}. Duplicados en finanzas: {finance_duplicates}.'),
        ('Estudiantes reconstruidos', *key_completeness(full, physical['academic'], 'id_estudiante')),
    ])

    disjunction = []
    for key, id_col, label in (
        ('academic', 'id_estudiante', 'Disyunción y ubicación de estudiantes'),
        ('enroll', 'id_inscripcion', 'Disyunción y ubicación de inscripciones'),
        ('grades', 'id_inscripcion', 'Disyunción y ubicación de calificaciones'),
    ):
        duplicados = sorted(set(duplicate_ids(g[key], id_col)) | set(duplicate_ids(physical[key], id_col)))
        incorrectos = set()
        for r in g[key] + physical[key]:
            node = r['nodo_origen']
            if r[id_col] // 1000 != node or (
                key == 'academic' and r['id_campus'] != node
            ) or (key == 'enroll' and r['id_estudiante'] // 1000 != node):
                incorrectos.add((r[id_col], node))
        disjunction.append((label, not duplicados and not incorrectos,
                            f'IDs repetidos: {duplicados}. Pares (ID, nodo) mal ubicados: {sorted(incorrectos)}.'))
    if contact_columns is not None and finance_columns is not None:
        compartidas = contact_columns & finance_columns
        disjunction.append(('Disyunción vertical: atributos compartidos', compartidas == {'id_estudiante'},
                            f'Columnas compartidas: {", ".join(sorted(compartidas)) or "ninguna"}. Solo se espera id_estudiante.'))

    reconstruction = [
        ('Reconstrucción horizontal: inscripciones', same('enroll', INS), f'{len(i)} filas de la vista frente a {len(physical["enroll"])} físicas'),
        ('Reconstrucción horizontal derivada: calificaciones', same('grades', CAL), f'{len(c)} notas globales'),
        ('Integridad referencial horizontal',
         all((r['id_estudiante'], r['nodo_origen']) in pairs for r in i) and all((r['id_inscripcion'], r['nodo_origen']) in ipairs for r in c),
         'Inscripción con estudiante y nota con inscripción del mismo nodo.'),
        ('Reconstrucción vertical: JOIN', bag(vertical, ADMIN) == bag(expected_vertical, ADMIN), 'Comparación de todos los atributos con fragmentos físicos'),
        ('Reconstrucción híbrida: UNION ALL + JOIN',
         same('academic', ACA) and bag(full, FULL + ('nodo_origen',)) == bag(expected_full, FULL + ('nodo_origen',))
         and bag(full, ('id_estudiante',)) == bag(a, ('id_estudiante',)),
         'Comparación de filas y atributos de los fragmentos'),
        ('Réplica completa del catálogo', same('replicas', CAMP) and all(
            bag(local[n]['replicas'], CAMP) == bag(local[1]['replicas'], CAMP) for n in (2, 3)
        ) and {r['id_campus'] for r in local[1]['replicas']} == {1, 2, 3} and len(local[1]['replicas']) == 3,
         f'{len(rep)} copias de filas reportadas. Se esperan tres catálogos iguales, con 3 filas por nodo.'),
    ]
    baseline = [
        (f'{label} de la carga de 15', EXPECTED <= cargados, f'IDs iniciales faltantes: {sorted(EXPECTED - cargados)}.')
        for label, cargados in (('Estudiantes', ids), ('Inscripciones', insids), ('Calificaciones', {r['id_inscripcion'] for r in c}))
    ]
    baseline.append(('Referencia administrativa inicial', bag(vertical, ADMIN) == bag(reference, ADMIN),
                     'Comparación de los datos administrativos con la referencia histórica.'))
    return {
        'completitud': completeness, 'disyuncion': disjunction,
        'reconstruccion': reconstruction, 'referencia': baseline,
    }


def checks(g, local, contact, finance, reference):
    return [item for group in check_groups(g, local, contact, finance, reference).values() for item in group]
