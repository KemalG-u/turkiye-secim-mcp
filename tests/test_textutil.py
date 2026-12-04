from turkiye_secim_mcp.textutil import fold, title_tr


def test_fold_turkish_case_and_diacritics():
    assert fold("İSKENDERUN") == fold("iskenderun") == fold("Iskenderun") == "iskenderun"
    assert fold("ŞANLIURFA") == "sanliurfa"
    assert fold("Hatay ") == "hatay"
    assert fold("ELAZIĞ") == "elazig"


def test_title_tr():
    assert title_tr("İSKENDERUN") == "İskenderun"
    assert title_tr("AFYONKARAHİSAR") == "Afyonkarahisar"
    assert title_tr("ŞANLIURFA") == "Şanlıurfa"
    assert title_tr("IĞDIR") == "Iğdır"
