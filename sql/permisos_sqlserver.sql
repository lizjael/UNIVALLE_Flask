-- Ejecutar como administrador en cada SQL Server, solo sobre bases existentes.
-- Repetir cambiando USE a academica_het en Liz y Yamil.
USE academica_hom;
GO
IF SUSER_ID(N'academica_app') IS NULL THROW 50001, 'Falta crear login academica_app con su clave privada', 1;
IF USER_ID(N'academica_app') IS NULL CREATE USER academica_app FOR LOGIN academica_app;
GRANT SELECT ON SCHEMA::dbo TO academica_app;
GRANT INSERT, UPDATE, DELETE ON dbo.inscripcion TO academica_app;
GRANT INSERT, UPDATE, DELETE ON dbo.calificacion TO academica_app;
GRANT INSERT, UPDATE, DELETE ON dbo.estudiante_academico TO academica_app;
-- Ejecutar el GRANT de contacto únicamente en Liz, en ambas bases:
-- GRANT INSERT, UPDATE, DELETE ON dbo.estudiante_contacto TO academica_app;
-- Ejecutar el GRANT de finanzas únicamente en Yamil, en ambas bases:
-- GRANT INSERT, UPDATE, DELETE ON dbo.estudiante_financiero TO academica_app;
GO
