import unittest
from integrity import checks
class TestIntegrity(unittest.TestCase):
    def test_reference_and_new_enrollment(self):
        local={}; contact=[]; finance=[]; reference=[]
        for n,name in [(1,'Cochabamba'),(2,'La Paz'),(3,'Santa Cruz')]:
            local[n]={k:[] for k in ('academic','enroll','grades','replicas')}
            local[n]['replicas']=[dict(id_campus=i,nombre=s) for i,s in [(1,'Cochabamba'),(2,'La Paz'),(3,'Santa Cruz')]]
            for i in range(1,6):
                id=n*1000+i
                a=dict(id_estudiante=id,codigo=str(id),nombre='Ana',apellido='Rojas',carrera='Sistemas',semestre=3,id_campus=n)
                ct=dict(id_estudiante=id,ci=str(id),direccion='Calle',telefono='000',correo_personal='a@example.com')
                f=dict(id_estudiante=id,tipo_beca='Ninguna',estado_solvencia='Solvente')
                local[n]['academic'].append(a); local[n]['enroll'].append(dict(id_inscripcion=id,id_estudiante=id,asignatura='BD',gestion='2026-2')); local[n]['grades'].append(dict(id_inscripcion=id,nota=80)); contact.append(ct); finance.append(f); reference.append(dict(ct,**f))
        local[3]['enroll'].append(dict(id_inscripcion=3006,id_estudiante=3001,asignatura='Redes',gestion='2026-2'))
        g={k:[dict(r,nodo_origen=n) for n,d in local.items() for r in d[k]] for k in local[1]}
        g['vertical']=reference.copy(); g['full']=[dict(r,**{k:v for k,v in a.items() if k!='id_estudiante'}) for r,a in zip(g['academic'],reference)]
        self.assertTrue(all(ok for _,ok,_ in checks(g,local,contact,finance,reference)))
        g['enroll'].pop(); self.assertFalse(dict((name,ok) for name,ok,_ in checks(g,local,contact,finance,reference))['Reconstrucción horizontal: inscripciones'])
if __name__=='__main__': unittest.main()
