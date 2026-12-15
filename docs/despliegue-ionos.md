# Producción en IONOS

Eleven Boutique corre en el VPS `atlas-prod-01`, compartido con otras apps de Atlas Tech. No toques
sus contenedores ni sus bases.

## Despliegue

Cada push a `main` corre `.github/workflows/deploy.yml`: pruebas, auditoría de dependencias y
«Deploy a IONOS». Ese paso manda el código por SSH con la llave `github-actions-eleven-boutique`,
que en el servidor está restringida (`restrict,command="/usr/local/bin/eleven-deploy"`): no da
terminal, solo corre `deploy/ionos/eleven-deploy`, que recibe el código, lo construye, lo levanta
y espera a que la API y el sitio queden sanos.

- La versión anterior queda en `/srv/apps/eleven-boutique/src.anterior`.
- El commit desplegado está en `src/.commit_desplegado`.

### Si cambias `deploy/ionos/docker-compose.yml` o `deploy/ionos/eleven-deploy`

El despliegue automático **no** los toma del repo: con ellos, quien robara la llave podría hacerse
root (montar el socket de Docker, modo privilegiado). Si el compose del repo difiere del servidor,
el despliegue se detiene con un aviso. Revisa el cambio y cópialo a mano antes de hacer push:

```sh
scp deploy/ionos/docker-compose.yml ionos:/srv/apps/eleven-boutique/docker-compose.yml
scp deploy/ionos/eleven-deploy ionos:/usr/local/bin/eleven-deploy   # root:root 0755
```

## Red

- `eleven-web` y `eleven-api` comparten la red interna `eleven_interno` (172.31.11.0/29, sin
  salida a internet). La API escucha solo en 172.31.11.2: ninguna otra app la alcanza.
- Los dos siguen en la red `edge`: el sitio para que Caddy le llegue, la API para salir a
  PostgreSQL y a Atlas ONE.
- La API cree `X-Forwarded-For` solo del sitio (172.31.11.3) y salta a Caddy (`edge`); Caddy
  descarta el que mande el visitante, así que la IP no se puede falsificar.

## Base de datos

Base `eleven_boutique` con su usuario en el contenedor `postgres` compartido. Ninguna base del
servidor admite conexiones de `PUBLIC`: solo su dueño, el superusuario y `cortex_monitor`
(monitoreo). Respaldo de los permisos anteriores y script para deshacerlo en
`/srv/backups/seguridad/`.

## Registros

- Accesos al sitio (Caddy, JSON): `docker exec caddy tail /data/logs/eleven-access.log`. Rota a
  20 MB y guarda 30 días. Caddy oculta Cookie y Authorization.
- API: `docker logs eleven-api`. Cada login del panel deja `admin login ok|rechazado ... ip=` (y `admin segundo paso rechazado` si el código falla).
- Intentos de login en la base (`login_attempts`, con IP, 30 días).
- Sincronización con Atlas ONE: `/var/log/eleven-sync.log`.

## Respaldos

- Base: `/srv/backups/pg_backup.sh`, diario a las 03:30, 14 días.
- Fotos subidas (volumen `eleven-boutique_eleven_media`): `/usr/local/bin/eleven-media-backup.sh`,
  diario a las 03:45, 14 días, en `/srv/backups/eleven-media/`.

Ambos viven en el mismo disco del servidor: no protegen contra perder el servidor.

## Verificación en dos pasos del panel

Todos los usuarios del panel la tienen obligatoria: el primer login después de activarla pide configurar una app de autenticación y entrega 10 códigos de respaldo. Si alguien pierde el teléfono y ya no tiene códigos:

```sh
ssh ionos docker exec eleven-api python -m scripts.create_admin <correo> --reset-mfa
```

Quita su segundo paso y cierra sus sesiones; en su siguiente login la configura de nuevo. `ADMIN_MFA_REQUIRED=false` la apaga para quien no la haya configurado (solo para trabajo local).
