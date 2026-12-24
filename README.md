# McStore

Tienda de mods de Minecraft (Bedrock) y homebrew para PS4, con servidor propio y actualizacion desde la app.
Minecraft (Bedrock) mod store and PS4 homebrew, with its own server and in-app updates.

**Creado por / Created by [Y4ll](https://github.com/Y4ll)**

## Contenido / Contents

- `McStore.pkg` - la app para PS4 / the PS4 app
- `server.py` - servidor (Python 3.8+, sin dependencias; Pillow opcional para miniaturas)
- `subir.html` - pagina para subir archivos desde el telefono
- `build_catalog.py`, `catalog.json` - catalogo
- `VERSION`, `app_update.json` - datos de actualizacion de la app

## Seguridad del servidor / Server security (opcional)

| Variable | Efecto |
|---|---|
| `MCSTORE_ADMIN_KEY` | Si se define, `PUT /up` y `PUT /token` exigen el header `X-McStore-Key` |
| `MCSTORE_UP_MAX` | Maximo de subidas por minuto por IP (por defecto 20) |
| `GITHUB_TOKEN` | Token para el modo creador (publicar al catalogo) |
| `CF_API_KEY` | Clave de CurseForge para el catalogo en linea |
| `MCSTORE_REQ_MAX` | Maximo de peticiones por minuto y por IP (por defecto 600) |
| `MCSTORE_MAX_TOTAL_MB` | Tope total de la carpeta `files/` (por defecto 2048) |
| `MCSTORE_MAX_DL_MB` | Tope por archivo bajado de internet (por defecto 300) |
| `MCSTORE_HOST` | `127.0.0.1` para aceptar solo conexiones de la misma maquina (por defecto `0.0.0.0`) |
| `MCSTORE_CERT` / `MCSTORE_CERT_KEY` | Activan HTTPS opcional (el cliente tiene que soportarlo) |

Las subidas revisan que el contenido coincida con la extension (zip valido, cabecera ELF/PKG), limitan el tamano (80 MB por archivo) y bloquean la IP tras demasiados intentos fallidos de clave.

## Licencia y credito / License and credit

- Codigo: licencia **MIT** (ver [LICENSE](LICENSE)).
- Contenido original del autor (capturas, imagenes, textos, diseno): **CC BY 4.0** (ver [LICENSE-CONTENT.md](LICENSE-CONTENT.md)).

**Si republicas, redistribuyes o modificas este proyecto, tienes que dar credito visible: "McStore por Y4ll" con enlace a este repositorio, y conservar [LICENSE](LICENSE) y [NOTICE](NOTICE).**

If you republish, redistribute or modify this project, you must give visible credit ("McStore by Y4ll", linking to this repository) and keep [LICENSE](LICENSE) and [NOTICE](NOTICE).

La app de PS4 muestra el aviso (c) 2026 Y4ll en la pantalla de inicio y en la ayuda, y cada archivo del codigo lleva el copyright en su encabezado.

El contenido de terceros (mods, musica, imagenes, etc.) pertenece a sus autores y mantiene sus propias licencias. Ver [NOTICE](NOTICE).

## Aviso / Disclaimer

Proyecto de aficionado, sin afiliacion con Mojang, Microsoft, Sony ni CurseForge. Usalo bajo tu propia responsabilidad.
