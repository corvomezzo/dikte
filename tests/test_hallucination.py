import pytest

from server.stt import clean_text


@pytest.mark.parametrize("raw", [
    "Altyazı M.K.",
    "ALTYAZI M.K",
    "Alt yazı M.K.",
    "İzlediğiniz için teşekkürler.",
    "İZLEDİĞİNİZ İÇİN TEŞEKKÜRLER",
    "İzlediğiniz için teşekkür ederim.",
    "Altyazı M.K. İzlediğiniz için teşekkürler.",
    "Thanks for watching!",
    "Subtitles by the Amara.org community",
])
def test_hallucination_only_becomes_empty(raw):
    assert clean_text(raw) == ""


@pytest.mark.parametrize("raw, expected", [
    ("Yarın saat üçte toplantı var, raporu hazırla. Altyazı M.K.", "Yarın saat üçte toplantı var, raporu hazırla."),
    ("Raporu gönder Altyazı M.K.", "Raporu gönder"),
    ("Raporu gönder. Abone olmayı unutmayın.", "Raporu gönder."),
    ("Altyazı M.K. Yarın görüşelim.", "Yarın görüşelim."),
    ("Mesajı yaz. Altyazılar Ahmet tarafından. İzlediğiniz için teşekkürler", "Mesajı yaz."),
])
def test_edges_are_stripped(raw, expected):
    assert clean_text(raw) == expected


@pytest.mark.parametrize("raw", [
    "Dinlediğiniz için teşekkürler, izlediğiniz için teşekkürler demeyeceğim.",
    "Toplantıya geldiğiniz için teşekkürler, şimdi başlayalım.",
    "Önce izlediğiniz için teşekkürler diyorum sonra başlıyorum, çok sağ ol.",
    "Müşteriye teşekkürler yaz ve altyazı dosyasını gönder.",
    "Çok teşekkürler.",
    "Altyazı rengini maviye çevir.",
    "Reelin altyazı",
    "Bitti. Altyazı",
])
def test_real_sentences_unchanged(raw):
    assert clean_text(raw) == raw
