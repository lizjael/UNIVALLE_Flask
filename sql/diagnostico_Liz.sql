-- Ejecutar conectado como academica_app (autenticación SQL Server), no como adminliz.
-- Si falla un enlace, el administrador debe revisar su mapeo de login para academica_app.
USE academica_hom;
GO
SELECT ORIGINAL_LOGIN() AS login_actual, DB_NAME() AS base_actual;
EXEC sp_testlinkedserver N'LPZ';
EXEC sp_testlinkedserver N'SCZ_SQL';
SELECT COUNT(*) AS estudiantes FROM dbo.v_estudiante_global;
SELECT COUNT(*) AS completos FROM dbo.v_estudiante_completo;
SELECT COUNT(*) AS verticales FROM dbo.v_administrativo_vertical;
SELECT COUNT(*) AS inscripciones FROM dbo.v_inscripcion_global;
GO
USE academica_het;
GO
EXEC sp_testlinkedserver N'LPZ';
EXEC sp_testlinkedserver N'SCZ_PG';
SELECT COUNT(*) AS estudiantes FROM dbo.v_estudiante_global;
SELECT COUNT(*) AS completos FROM dbo.v_estudiante_completo;
SELECT COUNT(*) AS verticales FROM dbo.v_administrativo_vertical;
SELECT COUNT(*) AS inscripciones FROM dbo.v_inscripcion_global;
GO
