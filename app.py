from flask import Flask, render_template, request, redirect, url_for, flash
import boto3
from botocore.client import Config
import uuid

app = Flask(__name__)
app.secret_key = "local-secret-key"

ENDPOINT_URL = "http://localhost:9000"
ACCESS_KEY = "rustfsadmin"
SECRET_KEY = "rustfsadmin"
BUCKET_NAME = "photo-storage"

s3 = boto3.client(
    "s3",
    endpoint_url=ENDPOINT_URL,
    aws_access_key_id=ACCESS_KEY,
    aws_secret_access_key=SECRET_KEY,
    config=Config(signature_version="s3v4"),
    region_name="ap-southeast-3"
)

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg"}

def is_allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

@app.route("/", methods=["GET"])
def index():
    files_data = []
    error_msg = None

    try:
        response = s3.list_objects_v2(Bucket=BUCKET_NAME)
        objects = response.get("Contents", [])

        for obj in objects:
            key = obj["Key"]
            head = s3.head_object(Bucket=BUCKET_NAME, Key=key)
            
            image_url = s3.generate_presigned_url(
                "get_object",
                Params={"Bucket": BUCKET_NAME, "Key": key},
                ExpiresIn=3600
            )

            files_data.append({
                "key": key,
                "url": image_url,
                "size_bytes": head["ContentLength"],
                "size_kb": round(head["ContentLength"] / 1024, 2),
                "content_type": head.get("ContentType", "-"),
                "last_modified": head["LastModified"].strftime("%Y-%m-%d %H:%M:%S %Z"),
                "etag": head.get("ETag", "-").strip('"')
            })
    except Exception as e:
        error_msg = f"Gagal mengambil data dari RustFS: {str(e)}"

    return render_template("index.html", files=files_data, error=error_msg, bucket=BUCKET_NAME)

@app.route("/upload", methods=["POST"])
def upload_file():
    if "file" not in request.files:
        flash("Tidak ada file yang dipilih.", "error")
        return redirect(url_for("index"))

    file = request.files["file"]

    if file.filename == "":
        flash("Nama file kosong.", "error")
        return redirect(url_for("index"))

    if not is_allowed_file(file.filename):
        flash("Format file tidak didukung. Gunakan PNG, JPG, JPEG.", "error")
        return redirect(url_for("index"))

    try:
        object_key = f"{uuid.uuid4().hex}_{file.filename}"

        s3.put_object(
            Bucket=BUCKET_NAME,
            Key=object_key,
            Body=file.read(),
            ContentType=file.content_type
        )
        flash(f"Berhasil mengunggah '{file.filename}' ke sebagai object '{object_key}'", "success")
    except Exception as e:
        flash(f"Terjadi kesalahan saat upload: {str(e)}", "error")

    return redirect(url_for("index"))

if __name__ == "__main__":
    app.run(host="localhost", port=5000, debug=True)