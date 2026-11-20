import midtransclient

from decimal import Decimal
from django.conf import settings

# ==========================================
# CLIENT MIDTRANS CORE API LAMA
# Untuk pembayaran QRIS dari kasir
# ==========================================


def get_midtrans_client():
    return midtransclient.CoreApi(
        is_production=settings.MIDTRANS_IS_PRODUCTION,
        server_key=settings.MIDTRANS_SERVER_KEY,
        client_key=settings.MIDTRANS_CLIENT_KEY,
    )


# ==========================================
# CLIENT MIDTRANS CORE API SNAP
# Untuk verifikasi pembayaran pelanggan
# ==========================================


def get_midtrans_snap_client():
    return midtransclient.CoreApi(
        is_production=settings.MIDTRANS_IS_PRODUCTION,
        server_key=settings.MIDTRANS_SNAP_SERVER_KEY,
        client_key=settings.MIDTRANS_CLIENT_KEY,
    )


# ==========================================
# MEMBUAT TRANSAKSI QRIS KASIR
# ==========================================


def create_qris_transaction(order_id, amount):

    amount = Decimal(str(amount))

    if amount <= 0:
        raise ValueError("Nominal pembayaran harus lebih dari nol.")

    if amount != amount.to_integral_value():
        raise ValueError("Nominal QRIS harus berupa bilangan bulat.")

    parameter = {
        "payment_type": "qris",
        "transaction_details": {
            "order_id": order_id,
            "gross_amount": int(amount),
        },
    }

    client = get_midtrans_client()

    response = client.charge(parameter)

    return response


# ==========================================
# MEMBUAT TRANSAKSI SNAP PELANGGAN
# ==========================================


def create_snap_transaction(order_id, amount, customer_name, finish_url):

    amount = Decimal(str(amount))

    if amount <= 0:
        raise ValueError("Nominal pembayaran harus lebih dari nol.")

    if amount != amount.to_integral_value():
        raise ValueError("Nominal pembayaran harus berupa bilangan bulat.")

    parameter = {
        "transaction_details": {
            "order_id": order_id,
            "gross_amount": int(amount),
        },
        "customer_details": {
            "first_name": customer_name,
        },
        "callbacks": {
            "finish": finish_url,
        },
    }

    client = midtransclient.Snap(
        is_production=settings.MIDTRANS_IS_PRODUCTION,
        server_key=settings.MIDTRANS_SNAP_SERVER_KEY,
        client_key=settings.MIDTRANS_CLIENT_KEY,
    )

    response = client.create_transaction(parameter)

    return response
