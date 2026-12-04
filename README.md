# turkiye-secim-mcp

[Türkçe](#türkçe) | [English](#english)

> Durum / Status: **v0.1, yerel geliştirme sürümü. Henüz yayımlanmadı** (PyPI / GitHub yok). / Local development build, not published.

---

## Türkçe

Türkiye seçim sonuçlarını, YSK Açık Veri Portalı'ndan, bir yapay zekâ asistanına (Claude, Cursor vb.) doğrudan sorulabilir hale getiren MCP sunucusu. "2018 ile 2023 arasında Hatay'da CHP'nin oyu ilçe ilçe nasıl değişti?" gibi soruları cevaplar; yorum yapmaz, yalnız YSK sayılarını ve farkları aktarır.

> **Veri YSK'nındır. Bu paket veri içermez.** Sorduğunuz kısım, sizin makinenizin önbellek dizinine YSK'nın kendi sunucusundan indirilir (`TURKIYE_SECIM_CACHE_DIR` ile değiştirilebilir). Veri depoda ve pakette yayımlanmaz; yalnız testlerde küçük kesitler vardır. Ayrıntı: [VERI-LISANSI.md](VERI-LISANSI.md).

**Kapsam:** milletvekili genel seçimleri 2011, 7 Haziran 2015, 1 Kasım 2015, 2018, 2023; cumhurbaşkanı seçimleri 2014, 2018, 2023 (1. ve 2. tur). Düzey: Türkiye / il / ilçe.

### Örnek sorular

- "2018 ile 2023 arasında Hatay'da CHP'nin oy oranı ilçe ilçe nasıl değişti? En çok artan 5 ilçe hangisi?"
- "2023 milletvekili seçiminde Türkiye genelinde katılımı en düşük 10 ilçe hangisi?"
- "2015 Haziran ile Kasım arasında AK Parti'nin Türkiye geneli oy oranı kaç puan değişti?"
- "2014 ve 2018 cumhurbaşkanlığı seçiminde Erdoğan'ın Şanlıurfa'daki oyu nasıl değişti?"
- "2023'te İskenderun'da hangi parti ne kadar oy aldı, 2018'e göre fark ne?"
- "2011'den 2023'e MHP'nin İstanbul'daki oy oranı kaç puan değişti?"
- "2023 cumhurbaşkanlığı 2. turda Türkiye genelinde kim kaç oy aldı?"
- "Bu verilerin kaynağı ve lisansı nedir?" (`get_sources` cevaplar)

### Önemli: sayılar HAM'dır

Araçlar YSK Açık Veri API'sinin sandık toplamlarını **ham** okur ve her yanıtta `data_label: "ham"` ile kaynak, indirme tarihi ve uyarılar verir. 2018 ve 2023 milletvekili seçiminde ittifak işaretli oylar partilere **dağıtılmaz** (ayrı listelenir); bu yüzden parti oyları YSK'nın ilan ettiği toplamdan küçük olabilir (örnek: Hatay 2023'te AK Parti ham 286.568, YSK il PDF'inde ilan edilen 290.055). Bu paket resmî sonuç yerine geçmez; esas olan YSK'nın ilan ettiği sonuçtur. Her seçimin resmî kaynağı `get_sources` çıktısındadır.

Parti adları seçimler arasında çoğunlukla aynı kısaltmayla eşleşir. Adı değişen ya da başka listeden girenler için yalnız kaynaklı küçük bir tablo vardır (şimdilik: HDP 2015/2018, 2023'te Yeşil Sol Parti listesinden girdi; **oylar birleştirilmez**, not düşülür).

### Kurulum

Python ≥ 3.11 gerekir (FastMCP 4 şartı). Yayımlandığında tek satır: `uvx turkiye-secim-mcp` (**şu an yok, yayın yapılmadı**). Şimdilik yerel:

```bash
git clone <bu depo> turkiye-secim-mcp   # ya da mevcut klasör
cd turkiye-secim-mcp
uv venv .venv
uv pip install -e ".[dev]"
.venv/Scripts/python.exe -m pytest       # ağsız testler (Windows; Linux/macOS: .venv/bin/python)
```

### İlk kullanım: tek seferlik hazırlık

İl düzeyindeki sorular (ör. Türkiye ve il sonuçları, iki seçimin il farkı) hemen çalışır: birkaç küçük istekle gelir. **Türkiye geneli ilçe soruları** (ilçe sıralaması, ilçe araması, ilçe tablosu) için seçimin ilçe verisi bir kerede indirilir: seçim başına 81 küçük istek, YSK'ya nazik davranıldığı için yaklaşık 2 dakika (ölçülen: 91 istek, 105 sn). Bundan sonra her sorgu birkaç saniyede biter.

```bash
.venv/Scripts/python.exe -m turkiye_secim_mcp --hazirla 2023-05-14-mv 2018-06-24-mv   # seçilen seçimler
.venv/Scripts/python.exe -m turkiye_secim_mcp --hazirla                                # hepsi (9 seçim, ~16 dk)
.venv/Scripts/python.exe -m turkiye_secim_mcp --durum                                  # hangisi hazır
```

Hazırlık ilerleme mesajı yazar, kesilirse kaldığı yerden devam eder. Hazırlık yapılmadan ilçe sorusu sorulursa araç ne olduğunu ve ne kadar süreceğini sade söyler; asistan `prepare_data` aracıyla indirmeyi kendisi de yapabilir (her çağrı en çok 45 sn, bitene dek yinelenir).

### Claude Code

```bash
claude mcp add turkiye-secim -- <klasör>/.venv/Scripts/python.exe -m turkiye_secim_mcp
# yayımlandıktan sonra: claude mcp add turkiye-secim -- uvx turkiye-secim-mcp
```

### Claude Desktop (`claude_desktop_config.json`)

Yerel yol (`<klasör>` yerine proje klasörünüzün tam yolunu yazın):

```json
{
  "mcpServers": {
    "turkiye-secim": {
      "command": "<klasör>/.venv/Scripts/python.exe",
      "args": ["-m", "turkiye_secim_mcp"]
    }
  }
}
```

Yayımlandıktan sonra (şimdilik çalışmaz):

```json
{ "mcpServers": { "turkiye-secim": { "command": "uvx", "args": ["turkiye-secim-mcp"] } } }
```

### Araçlar

| Araç | Ne yapar |
|---|---|
| `list_elections` | Kullanılabilir seçimler ve kimlikleri (`2018-06-24-mv`, `2023-05-14-cb`, ...) |
| `search_place` | İl/ilçe arama; Türkçe karakter ve büyük-küçük harf duyarsız ("hatay", "ISKENDERUN", "urfa") |
| `get_results` | Türkiye / il / ilçe sonucu: kayıtlı seçmen, katılım, geçerli/geçersiz oy, parti veya aday oyları |
| `get_turnout` | Katılım ve sıralama (il, bir ilin ilçeleri ya da Türkiye geneli ilçeler) |
| `compare_elections` | İki seçim arası fark: oy oranı **puan** farkı, oy farkı, katılım farkı; Türkiye / il / ilçe ya da il/ilçe tablosu |
| `rank_districts` | İlçe sıralaması: parti oy oranı, oy sayısı, katılım ya da başka seçime göre değişim; Türkiye geneli veya il içi |
| `get_sources` | Her verinin kaynağı, indirme tarihi, ham/resmî açıklaması, lisans notu, parti soy zinciri tablosu |
| `prepare_data` | Bir seçimin ilçe verisini bu bilgisayara indirir (tek seferlik), durumu gösterir |

### Sınırlar (v0.1)

Yerel seçimler, halkoylaması, sandık düzeyi ve ittifak oylarının dağıtılmış hali yoktur. Türkiye düzeyinde kayıtlı seçmen/katılım yalnız yurt içi sandıkları kapsar (API yurt dışı seçmen sayısını o satırda vermiyor). İlçe kimlikleri seçimler arası sabit değildir: ilçeler (il, ilçe adı) ile eşleştirilir, adı ya da sınırı değişenler eşleşmez ve yanıtta sayılır. 2011 milletvekili seçiminde bağımsız oyları tek kalemdir. Bu araç yorum üretmez.

### Veri ve nezaket

YSK'nın verisi YSK'nındır; açık bir lisans metni bulunamadığından veri bu depoda yayımlanmaz, kod MIT lisanslıdır. YSK'ya nazik davranılır: istekler arasında en az 0,5 sn, yerel önbellek, 15 sn zaman aşımı, `turkiye-secim-mcp/0.1` kullanıcı kimliği, yalnız `acikveri.ysk.gov.tr/api/`. `sonuc.ysk.gov.tr` (CAPTCHA'lı) kullanılmaz.

---

## English

An MCP server that lets an AI assistant (Claude, Cursor, ...) query Turkish election results from the YSK (Supreme Election Council) Open Data Portal, including cross-election comparison and district rankings. It reports numbers and differences; it does not interpret them.

> **The data belongs to YSK. This package bundles no data.** What you query is downloaded from YSK into your own user cache directory (override with `TURKIYE_SECIM_CACHE_DIR`). See [VERI-LISANSI.md](VERI-LISANSI.md).

**Coverage:** parliamentary elections 2011, June 2015, November 2015, 2018, 2023; presidential 2014, 2018, 2023 (rounds 1 and 2); levels Turkey / province (il) / district (ilce).

### Example questions

- "How did CHP's vote share change district by district in Hatay between 2018 and 2023?"
- "Which 10 districts had the lowest turnout in the 2023 parliamentary election?"
- "By how many points did AK Parti's national share change between June and November 2015?"
- "What are the sources and licence of this data?" (answered by `get_sources`)

### Important: figures are RAW

Tools read the YSK Open Data API's ballot-box totals as-is and label every response `data_label: "ham"` (raw) with source, download date and caveats. In the 2018 and 2023 parliamentary elections alliance-marked votes are **not** distributed to parties, so party totals can be lower than the YSK-declared ones (Hatay 2023: AK Parti raw 286,568 vs. 290,055 declared). This package does not replace the official results; the results declared by YSK prevail. Party names are matched by name across elections; the only lineage entry is a sourced note (HDP 2015/2018 vs. Yesil Sol Parti list in 2023) and votes are never merged.

### Install (local development)

Python >= 3.11. `uvx turkiye-secim-mcp` will work only after a release, which has **not** happened.

```bash
uv venv .venv
uv pip install -e ".[dev]"
.venv/Scripts/python.exe -m pytest   # offline tests
```

Province-level questions work immediately. Turkey-wide district questions need a one-time download per election (81 small requests, about 2 minutes, polite to YSK): `python -m turkiye_secim_mcp --hazirla [election-id ...]` (all elections if none given; `--durum` shows status). Without it the tools explain what is missing and how long it takes, and the `prepare_data` tool can do the download from inside the assistant.

Claude Code: `claude mcp add turkiye-secim -- <path-to>/.venv/Scripts/python.exe -m turkiye_secim_mcp`.
Claude Desktop: see the JSON block in the Turkish section (replace the path).

### Tools

`list_elections`, `search_place`, `get_results`, `get_turnout`, `compare_elections`, `rank_districts`, `get_sources`, `prepare_data` (see the table above).

### Limits (v0.1)

No local elections, referendums, ballot-box level or distributed alliance votes. Turkey-level registered voters/turnout cover domestic ballot boxes only. District ids are not stable across elections, so districts are matched by (province, name); unmatched ones are counted. The server reports numbers; it does not interpret them.
