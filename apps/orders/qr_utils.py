import qrcode

from io import BytesIO
from django.core.files.base import ContentFile
from django.urls import reverse


def generate_qr_code(meja, request):

    # URL katalog pelanggan berdasarkan token meja
    katalog_url = request.build_absolute_uri(
        reverse(
            "katalog_pelanggan",
            kwargs={
                "qr_token": meja.qr_token,
            },
        )
    )

    # Membuat QR Code
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=10,
        border=4,
    )

    qr.add_data(katalog_url)
    qr.make(fit=True)

    # Membuat gambar PNG
    gambar = qr.make_image(
        fill_color="black",
        back_color="white",
    )

    # Simpan gambar ke memori
    buffer = BytesIO()
    gambar.save(buffer, "PNG")

    buffer.seek(0)

    return ContentFile(
        buffer.getvalue(),
        name=f"qr-meja-{meja.nomor}.png",
    )
