import httpx

from app.config import settings


async def get_cog_info(object_key: str):
    """
    Obtiene los metadatos de un COG almacenado en RustFS
    mediante TiTiler.
    """

    cog_path = f"/vsis3/{settings.rustfs_bucket}/{object_key}"

    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.get(
            f"{settings.titiler_url}/cog/info",
            params={"url": cog_path}
        )

        response.raise_for_status()

        return response.json()


async def get_cog_tilejson(object_key: str):
    """
    Obtiene TileJSON para visualizar el COG en MapLibre.
    """

    cog_path = f"/vsis3/{settings.rustfs_bucket}/{object_key}"

    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.get(
            f"{settings.titiler_url}/cog/WebMercatorQuad/tilejson.json",
            params={"url": cog_path}
        )

        response.raise_for_status()

        return response.json()
