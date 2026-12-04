-- Ejecutar como administrador en cada SQL Server, solo sobre bases existentes.
-- Repetir cambiando USE a academica_het en Liz y Yamil.
USE academica_hom;
GO
IF SUSER_ID(N'academica_app') IS NULL THROW 50001, 'Falta crear login academica_app con su clave privada', 1;
IF USER_ID(N'academica_app') IS NULL CREATE USER academica_app FOR LOGIN academica_app;
GRANT SELECT ON SCHEMA::dbo TO academica_app;
GRANT INSERT ON dbo.inscripcion TO academica_app;
GO
