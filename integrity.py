from collections import Counter
ACA=('id_estudiante','codigo','nombre','apellido','carrera','semestre','id_campus')
CONTACT=('id_estudiante','ci','direccion','telefono','correo_personal')
FIN=('id_estudiante','tipo_beca','estado_solvencia')
ADMIN=CONTACT+FIN[1:]
FULL=ACA+ADMIN[1:]
INS=('id_inscripcion','id_estudiante','asignatura','gestion')
CAL=('id_inscripcion','nota')
CAMP=('id_campus','nombre')
EXPECTED={n*1000+i for n in (1,2,3) for i in range(1,6)}
def bag(rows,cols):
    return Counter(tuple(r[k] for k in cols) for r in rows)
def unique(rows,key):
    ids=[r[key] for r in rows]; return len(ids)==len(set(ids))
def checks(g, local, contact, finance, reference):
    a,i,c,rep,vertical,full=(g[k] for k in ('academic','enroll','grades','replicas','vertical','full'))
    ids={r['id_estudiante'] for r in a}
    insids={r['id_inscripcion'] for r in i}
    pairs={(r['id_estudiante'],r['nodo_origen']) for r in a}
    ipairs={(r['id_inscripcion'],r['nodo_origen']) for r in i}
    def physical(k):
        return [dict(r,nodo_origen=n) for n,data in local.items() for r in data[k]]
    def same(k,cols):
        return bag(g[k],cols+('nodo_origen',))==bag(physical(k),cols+('nodo_origen',))
    cid={r['id_estudiante'] for r in contact}; fid={r['id_estudiante'] for r in finance}
    cm={r['id_estudiante']:r for r in contact}; fm={r['id_estudiante']:r for r in finance}
    expected_vertical=[dict(cm[k],**{x:fm[k][x] for x in FIN[1:]}) for k in cid&fid]
    vm={r['id_estudiante']:r for r in expected_vertical}
    expected_full=[dict(r,**{x:vm[r['id_estudiante']][x] for x in ADMIN[1:]}) for r in a if r['id_estudiante'] in vm]
    def result(name,ok,detail): return (name,ok,detail)
    return [
      result('Completitud: estudiantes de la carga de 15',EXPECTED<=ids,f'IDs iniciales faltantes: {sorted(EXPECTED-ids)}; total actual: {len(a)}'),
      result('Completitud: inscripciones de la carga de 15',EXPECTED<=insids,f'IDs iniciales faltantes: {sorted(EXPECTED-insids)}; nuevas inscripciones permitidas'),
      result('Reconstrucción horizontal: inscripciones',same('enroll',INS),f'{len(i)} filas de la vista frente a {len(physical("enroll"))} físicas'),
      result('Reconstrucción horizontal derivada: calificaciones',same('grades',CAL),f'{len(c)} notas globales'),
      result('Disyunción y ubicación de estudiantes',unique(a,'id_estudiante') and all(r['id_campus']==r['nodo_origen']==r['id_estudiante']//1000 for r in a),'Sin claves repetidas ni campus incorrectos'),
      result('Disyunción de inscripciones y calificaciones',unique(i,'id_inscripcion') and unique(c,'id_inscripcion') and all(r['id_inscripcion']//1000==r['nodo_origen'] for r in i+c),'Claves únicas y rango del nodo'),
      result('Integridad referencial horizontal',all((r['id_estudiante'],r['nodo_origen']) in pairs for r in i) and all((r['id_inscripcion'],r['nodo_origen']) in ipairs for r in c),'Inscripción con estudiante; nota con inscripción'),
      result('Completitud vertical: correspondencia de claves',cid==fid==ids and unique(contact,'id_estudiante') and unique(finance,'id_estudiante'),'Las claves de los dos fragmentos y del académico coinciden'),
      result('Reconstrucción vertical: JOIN',bag(vertical,ADMIN)==bag(expected_vertical,ADMIN),'Comparación de todos los atributos con fragmentos físicos'),
      result('Referencia administrativa inicial',bag(vertical,ADMIN)==bag(reference,ADMIN),'Comparación exacta; cambios legítimos posteriores pueden diferir'),
      result('Reconstrucción híbrida: UNION ALL + JOIN',same('academic',ACA) and bag(full,FULL+('nodo_origen',))==bag(expected_full,FULL+('nodo_origen',)) and bag(full,('id_estudiante',))==bag(a,('id_estudiante',)),'Comparación de filas y atributos de los fragmentos'),
      result('Réplica completa del catálogo',same('replicas',CAMP) and all(bag(local[n]['replicas'],CAMP)==bag(local[1]['replicas'],CAMP) for n in (2,3)) and {r['id_campus'] for r in local[1]['replicas']}=={1,2,3} and len(local[1]['replicas'])==3,'Tres catálogos iguales, 3 filas cada uno'),
    ]
