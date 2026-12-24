import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
from app.config import settings


def get_rustfs_client(endpoint_url = None):
    return boto3.client(
        "s3",
        endpoint_url=endpoint_url or settings.rustfs_endpoint,
        aws_access_key_id=settings.rustfs_access_key,
        aws_secret_access_key=settings.rustfs_secret_key,
        region_name=settings.rustfs_region,
        config=Config(
            signature_version="s3v4",
            s3={"addressing_style": "path"},
        ),
    )


def generate_upload_url(
    object_key: str,
    content_type: str,
    expiration: int = 600,
):
    client = get_rustfs_client(
        settings.rustfs_public_endpoint
    )

    return client.generate_presigned_url(
        ClientMethod="put_object",
        Params={
            "Bucket": settings.rustfs_bucket,
            "Key": object_key,
            "ContentType": content_type,
        },
        ExpiresIn=expiration,
    )


def object_exists(object_key: str) -> bool:
    client = get_rustfs_client()

    try:
        client.head_object(
            Bucket=settings.rustfs_bucket,
            Key=object_key,
        )
        return True

    except ClientError as exc:
        error_code = exc.response.get(
            "Error", {}
        ).get("Code")

        if error_code in ("404", "NoSuchKey", "NotFound"):
            return False

        raise


def get_file_content(object_key: str) -> bytes:
    client = get_rustfs_client()

    response = client.get_object(
        Bucket=settings.rustfs_bucket,
        Key=object_key
    )

    return response["Body"].read()
