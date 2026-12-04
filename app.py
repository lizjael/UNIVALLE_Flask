import hmac, secrets, time
from concurrent.futures import ThreadPoolExecutor
from flask import Flask, render_template, request, redirect, url_for, flash, session, abort
from db import NODES, MODES, engine, query, connection, fetch, required
from academico import Conflicto, guardar
from gestion import bp as gestion_bp
from integrity import check_groups
app=Flask(__name__)
app.config.update(SECRET_KEY=required('APP_SECRET'),SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE='Strict')
app.register_blueprint(gestion_bp)
TABLES={'academic':'estudiante_academico','enroll':'inscripcion','grades':'calificacion','replicas':'campus'}
VIEWS={'academic':'v_estudiante_global','enroll':'v_inscripcion_global','grades':'v_calificacion_global','replicas':'v_campus_replicas','vertical':'v_administrativo_vertical','full':'v_estudiante_completo'}
def read_node(mode,node):
    start=time.perf_counter(); schema='public' if engine(mode,node)=='PostgreSQL' else 'dbo'
    data={}; extra={}; extra_errors=[]
    try:
        with connection(mode,node) as cn:
            data={k:fetch(cn,f'SELECT * FROM {schema}.{t}') for k,t in TABLES.items()}
            for k,t in ({1:{'contact':'estudiante_contacto','reference':'estudiante_administrativo'},2:{'finance':'estudiante_financiero'}}.get(node,{})).items():
                try:
                    extra[k]=fetch(cn,f'SELECT * FROM dbo.{t}')
                    if k in ('contact','finance'):
                        columns=fetch(cn,"SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = 'dbo' AND TABLE_NAME = ?",(t,))
                        extra[k+'_columns']={r['column_name'].lower() for r in columns}
                except Exception as exc:
                    extra_errors.append(t); app.logger.warning('Fragmento %s no disponible: %s',t,type(exc).__name__)
        return dict(node=node,ok=True,data=data,extra=extra,extra_errors=extra_errors,ms=round((time.perf_counter()-start)*1000,1))
    except Exception as exc:
        app.logger.warning('Lectura de nodo %s/%s no disponible: %s',mode,node,type(exc).__name__)
        return dict(node=node,ok=False,data={},extra={},extra_errors=[],ms=round((time.perf_counter()-start)*1000,1))

from availability import collect_views

@app.get('/')
def index():
    mode=request.args.get('mode','het')
    if mode not in MODES: abort(400)
    session.setdefault('csrf',secrets.token_hex(32))
    start=time.perf_counter()
    with ThreadPoolExecutor(max_workers=3) as pool:
        statuses=list(pool.map(lambda n:read_node(mode,n),NODES))
    def read_view(v):
        return query(mode,1,f'SELECT * FROM dbo.{v}')
    def log_failure(v, exc):
        app.logger.warning(
        'Vista central %s/%s no disponible: %s',
        mode, v, type(exc).__name__
    )
    g,sources,errors,vertical=collect_views(statuses,VIEWS,read_view,log_failure)
    results={}
    if not errors and all(s['ok'] for s in statuses) and all(sources.get(k)=='central' for k in VIEWS):
        try: results=check_groups(g,{s['node']:s['data'] for s in statuses},**vertical)
        except Exception as exc: app.logger.warning('Validación no disponible: %s',type(exc).__name__); errors.append('Validación: revisar estructura de columnas')
    for rows in g.values(): rows.sort(key=lambda r:(r.get('nodo_origen',0),r.get('id_estudiante',r.get('id_inscripcion',r.get('id_campus',0)))))
    people={(r['id_estudiante'],r['nodo_origen']):r['nombre']+' '+r['apellido'] for r in g.get('academic',[])}
    grades={(r['id_inscripcion'],r['nodo_origen']):r['nota'] for r in g.get('grades',[])}
    enroll=[dict(r,estudiante=people.get((r['id_estudiante'],r['nodo_origen']),'—'),nota=grades.get((r['id_inscripcion'],r['nodo_origen']))) for r in g.get('enroll',[])]
    elapsed=round((time.perf_counter()-start)*1000,1)
    available=sum(s['ok'] for s in statuses)
    return render_template('index.html',mode=mode,modes=MODES,nodes=NODES,engine=engine,statuses=statuses,g=g,vertical=vertical,errors=errors,results=results,elapsed=elapsed,enroll=enroll,sources=sources,available=available)
@app.post('/inscripcion')
def enrollment():
    if not session.get('csrf') or not hmac.compare_digest(session['csrf'].encode(),request.form.get('csrf','').encode()): abort(403)
    mode=request.form.get('mode')
    if mode not in MODES: abort(400)
    try:
        node=int(request.form['node']); ident=int(request.form['id']); student=int(request.form['student'])
        subject=request.form['subject'].strip(); term=request.form['term'].strip()
        if node not in NODES or not all(node*1000<=x<=node*1000+999 for x in (ident,student)) or not (1<=len(subject)<=80 and 1<=len(term)<=10): raise ValueError()
    except (ValueError,KeyError):
        flash('Datos inválidos. Los IDs deben pertenecer al campus seleccionado.','error'); return redirect(url_for('index',mode=mode))
    try:
        guardar('inscripciones','crear',mode,node,ident,{'id_estudiante':student,'asignatura':subject,'gestion':term})
        flash(f'Inscripción {ident} confirmada en {NODES[node][0]} ({engine(mode,node)}).','ok')
    except Conflicto as exc:
        flash(str(exc),'error')
    except Exception:
        app.logger.exception('No se confirmó inscripción %s en nodo %s',ident,node)
        flash('No se confirmó la escritura. Revisa conexión, permisos, duplicados y estudiante. Consulta el nodo antes de reintentar.','error')
    return redirect(url_for('index',mode=mode))
if __name__=='__main__':
    from waitress import serve
    serve(app,host='127.0.0.1',port=5000)
