-- Tipo de próximo control en ausentismo.
-- El proyecto no usa migraciones de Django, por lo que el cambio de esquema
-- se aplica manualmente en cada entorno (MariaDB/MySQL).
ALTER TABLE ausentismo
    ADD COLUMN aus_tipo_proxcontrol VARCHAR(1) NULL DEFAULT NULL;

-- Rollback:
-- ALTER TABLE ausentismo
--     DROP COLUMN aus_tipo_proxcontrol;
