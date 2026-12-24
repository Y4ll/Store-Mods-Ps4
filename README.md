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

## Licencia y credito / License and credit

- Codigo: licencia **MIT** (ver [LICENSE](LICENSE)).
- Contenido original del autor (capturas, imagenes, textos, diseno): **CC BY 4.0** (ver [LICENSE-CONTENT.md](LICENSE-CONTENT.md)).

**Si republicas, redistribuyes o modificas este proyecto, tienes que dar credito visible: "McStore por Y4ll" con enlace a este repositorio, y conservar [LICENSE](LICENSE) y [NOTICE](NOTICE).**

If you republish, redistribute or modify this project, you must give visible credit ("McStore by Y4ll", linking to this repository) and keep [LICENSE](LICENSE) and [NOTICE](NOTICE).

El contenido de terceros (mods, musica, imagenes, etc.) pertenece a sus autores y mantiene sus propias licencias. Ver [NOTICE](NOTICE).

## Aviso / Disclaimer

Proyecto de aficionado, sin afiliacion con Mojang, Microsoft, Sony ni CurseForge. Usalo bajo tu propia responsabilidad.
