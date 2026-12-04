USE academica_hom;
GO
CREATE OR ALTER VIEW dbo.v_estudiante_global AS
SELECT CAST(id_estudiante AS INT) AS id_estudiante, CAST(codigo AS VARCHAR(20)) COLLATE DATABASE_DEFAULT AS codigo, CAST(nombre AS VARCHAR(50)) COLLATE DATABASE_DEFAULT AS nombre, CAST(apellido AS VARCHAR(50)) COLLATE DATABASE_DEFAULT AS apellido, CAST(carrera AS VARCHAR(60)) COLLATE DATABASE_DEFAULT AS carrera, CAST(semestre AS INT) AS semestre, CAST(id_campus AS INT) AS id_campus, 1 AS nodo_origen FROM dbo.estudiante_academico
UNION ALL
SELECT CAST(id_estudiante AS INT) AS id_estudiante, CAST(codigo AS VARCHAR(20)) COLLATE DATABASE_DEFAULT AS codigo, CAST(nombre AS VARCHAR(50)) COLLATE DATABASE_DEFAULT AS nombre, CAST(apellido AS VARCHAR(50)) COLLATE DATABASE_DEFAULT AS apellido, CAST(carrera AS VARCHAR(60)) COLLATE DATABASE_DEFAULT AS carrera, CAST(semestre AS INT) AS semestre, CAST(id_campus AS INT) AS id_campus, 2 AS nodo_origen FROM LPZ.academica_hom.dbo.estudiante_academico
UNION ALL
SELECT CAST(id_estudiante AS INT) AS id_estudiante, CAST(codigo AS VARCHAR(20)) COLLATE DATABASE_DEFAULT AS codigo, CAST(nombre AS VARCHAR(50)) COLLATE DATABASE_DEFAULT AS nombre, CAST(apellido AS VARCHAR(50)) COLLATE DATABASE_DEFAULT AS apellido, CAST(carrera AS VARCHAR(60)) COLLATE DATABASE_DEFAULT AS carrera, CAST(semestre AS INT) AS semestre, CAST(id_campus AS INT) AS id_campus, 3 AS nodo_origen FROM SCZ_SQL.academica_hom.dbo.estudiante_academico;
GO
CREATE OR ALTER VIEW dbo.v_inscripcion_global AS
SELECT CAST(id_inscripcion AS INT) AS id_inscripcion, CAST(id_estudiante AS INT) AS id_estudiante, CAST(asignatura AS VARCHAR(80)) COLLATE DATABASE_DEFAULT AS asignatura, CAST(gestion AS VARCHAR(10)) COLLATE DATABASE_DEFAULT AS gestion, 1 AS nodo_origen FROM dbo.inscripcion
UNION ALL
SELECT CAST(id_inscripcion AS INT) AS id_inscripcion, CAST(id_estudiante AS INT) AS id_estudiante, CAST(asignatura AS VARCHAR(80)) COLLATE DATABASE_DEFAULT AS asignatura, CAST(gestion AS VARCHAR(10)) COLLATE DATABASE_DEFAULT AS gestion, 2 AS nodo_origen FROM LPZ.academica_hom.dbo.inscripcion
UNION ALL
SELECT CAST(id_inscripcion AS INT) AS id_inscripcion, CAST(id_estudiante AS INT) AS id_estudiante, CAST(asignatura AS VARCHAR(80)) COLLATE DATABASE_DEFAULT AS asignatura, CAST(gestion AS VARCHAR(10)) COLLATE DATABASE_DEFAULT AS gestion, 3 AS nodo_origen FROM SCZ_SQL.academica_hom.dbo.inscripcion;
GO
CREATE OR ALTER VIEW dbo.v_calificacion_global AS
SELECT CAST(id_inscripcion AS INT) AS id_inscripcion, CAST(nota AS DECIMAL(5,2)) AS nota, 1 AS nodo_origen FROM dbo.calificacion
UNION ALL
SELECT CAST(id_inscripcion AS INT) AS id_inscripcion, CAST(nota AS DECIMAL(5,2)) AS nota, 2 AS nodo_origen FROM LPZ.academica_hom.dbo.calificacion
UNION ALL
SELECT CAST(id_inscripcion AS INT) AS id_inscripcion, CAST(nota AS DECIMAL(5,2)) AS nota, 3 AS nodo_origen FROM SCZ_SQL.academica_hom.dbo.calificacion;
GO
CREATE OR ALTER VIEW dbo.v_campus_replicas AS
SELECT CAST(id_campus AS INT) AS id_campus, CAST(nombre AS VARCHAR(40)) COLLATE DATABASE_DEFAULT AS nombre, 1 AS nodo_origen FROM dbo.campus
UNION ALL
SELECT CAST(id_campus AS INT) AS id_campus, CAST(nombre AS VARCHAR(40)) COLLATE DATABASE_DEFAULT AS nombre, 2 AS nodo_origen FROM LPZ.academica_hom.dbo.campus
UNION ALL
SELECT CAST(id_campus AS INT) AS id_campus, CAST(nombre AS VARCHAR(40)) COLLATE DATABASE_DEFAULT AS nombre, 3 AS nodo_origen FROM SCZ_SQL.academica_hom.dbo.campus;
GO
CREATE OR ALTER VIEW dbo.v_administrativo_vertical AS
SELECT c.id_estudiante,c.ci,c.direccion,c.telefono,c.correo_personal,
 f.tipo_beca COLLATE DATABASE_DEFAULT AS tipo_beca,
 f.estado_solvencia COLLATE DATABASE_DEFAULT AS estado_solvencia
FROM dbo.estudiante_contacto c
JOIN LPZ.academica_hom.dbo.estudiante_financiero f ON c.id_estudiante=f.id_estudiante;
GO
CREATE OR ALTER VIEW dbo.v_estudiante_completo AS
SELECT e.id_estudiante,e.codigo,e.nombre,e.apellido,e.carrera,e.semestre,e.id_campus,
 a.ci,a.direccion,a.telefono,a.correo_personal,a.tipo_beca,a.estado_solvencia,e.nodo_origen
FROM dbo.v_estudiante_global e JOIN dbo.v_administrativo_vertical a ON e.id_estudiante=a.id_estudiante;
GO
