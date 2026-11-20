from django import forms
from django.db.models import Q

from .models import JadwalShift, Karyawan, User

# =====================================================
# FORM MANAJEMEN SHIFT
# =====================================================


class JadwalShiftForm(forms.ModelForm):

    class Meta:
        model = JadwalShift

        fields = [
            "tanggal",
            "shift",
            "jam_mulai",
            "jam_selesai",
            "status_aktif",
        ]

        widgets = {
            "tanggal": forms.DateInput(
                attrs={
                    "type": "date",
                    "class": "form-control",
                }
            ),
            "shift": forms.Select(
                attrs={
                    "class": "form-control",
                }
            ),
            "jam_mulai": forms.TimeInput(
                attrs={
                    "type": "time",
                    "class": "form-control",
                }
            ),
            "jam_selesai": forms.TimeInput(
                attrs={
                    "type": "time",
                    "class": "form-control",
                }
            ),
            "status_aktif": forms.CheckboxInput(
                attrs={
                    "class": "form-check-input",
                }
            ),
        }

        labels = {
            "tanggal": "Tanggal Shift",
            "shift": "Nama Shift",
            "jam_mulai": "Jam Mulai",
            "jam_selesai": "Jam Selesai",
            "status_aktif": "Status Aktif",
        }

    def clean(self):
        cleaned_data = super().clean()

        jam_mulai = cleaned_data.get("jam_mulai")
        jam_selesai = cleaned_data.get("jam_selesai")

        if jam_mulai and jam_selesai and jam_mulai == jam_selesai:
            raise forms.ValidationError("Jam mulai dan jam selesai tidak boleh sama.")

        return cleaned_data


# =====================================================
# FORM DATA KARYAWAN
# =====================================================


class KaryawanForm(forms.ModelForm):

    user = forms.ModelChoiceField(
        queryset=User.objects.none(),
        required=False,
        empty_label="-- Tidak ada akun pengguna --",
        label="Akun Pengguna",
        widget=forms.Select(
            attrs={
                "class": "form-control",
            }
        ),
    )

    class Meta:
        model = Karyawan

        fields = [
            "user",
            "nama",
            "jabatan",
            "nomor_telepon",
            "alamat",
            "foto",
            "status_aktif",
        ]

        widgets = {
            "nama": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Masukkan nama lengkap karyawan",
                }
            ),
            "jabatan": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Contoh: Kasir, Kepala Dapur",
                }
            ),
            "nomor_telepon": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Masukkan nomor telepon",
                }
            ),
            "alamat": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "placeholder": "Masukkan alamat karyawan",
                    "rows": 3,
                }
            ),
            "foto": forms.ClearableFileInput(
                attrs={
                    "class": "form-control",
                    "accept": "image/*",
                }
            ),
            "status_aktif": forms.CheckboxInput(
                attrs={
                    "class": "form-check-input",
                }
            ),
        }

        labels = {
            "nama": "Nama Lengkap",
            "jabatan": "Jabatan",
            "nomor_telepon": "Nomor Telepon",
            "alamat": "Alamat",
            "foto": "Foto Karyawan",
            "status_aktif": "Status Aktif",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Hanya tampilkan akun yang belum terhubung
        # dengan karyawan lain.
        akun_tersedia = User.objects.filter(Q(karyawan__isnull=True))

        # Saat edit, akun milik karyawan yang sedang diedit
        # tetap boleh dipilih.
        if self.instance and self.instance.pk:
            akun_tersedia = User.objects.filter(
                Q(karyawan__isnull=True) | Q(karyawan=self.instance)
            )

        self.fields["user"].queryset = akun_tersedia.order_by("username")


# =====================================================
# FORM DATA USER
# =====================================================


class UserForm(forms.ModelForm):

    password = forms.CharField(
        required=False,
        label="Password",
        widget=forms.PasswordInput(
            attrs={
                "class": "form-control",
                "placeholder": "Masukkan password",
            }
        ),
    )

    class Meta:
        model = User

        fields = [
            "username",
            "email",
            "role",
            "is_active",
        ]

        widgets = {
            "username": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Masukkan username",
                }
            ),
            "email": forms.EmailInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Masukkan email",
                }
            ),
            "role": forms.Select(
                attrs={
                    "class": "form-control",
                }
            ),
            "is_active": forms.CheckboxInput(
                attrs={
                    "class": "form-check-input",
                }
            ),
        }

        labels = {
            "username": "Username",
            "email": "Email",
            "role": "Hak Akses / Role",
            "is_active": "Status Aktif",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Password wajib ketika membuat akun baru.
        if not self.instance.pk:
            self.fields["password"].required = True
        else:
            self.fields["password"].help_text = (
                "Kosongkan jika tidak ingin mengubah password."
            )

    def save(self, commit=True):
        user = super().save(commit=False)

        password = self.cleaned_data.get("password")

        if password:
            user.set_password(password)

        if commit:
            user.save()

        return user
