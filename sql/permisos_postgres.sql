-- Alberth: ejecutar en academica_het como administrador.
GRANT CONNECT ON DATABASE academica_het TO academica_app;
GRANT USAGE ON SCHEMA public TO academica_app;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO academica_app;
GRANT INSERT, UPDATE, DELETE ON public.inscripcion TO academica_app;
GRANT INSERT, UPDATE, DELETE ON public.calificacion TO academica_app;
GRANT INSERT, UPDATE, DELETE ON public.estudiante_academico TO academica_app;
