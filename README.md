# turkiye-secim-mcp

[Türkçe](#türkçe) | [English](#english)

> Durum / Status: **v0.1 dilim 1, yerel geliştirme taslağı. Henüz yayımlanmadı** (PyPI / GitHub yok). / Local development draft, not published.

---

## Türkçe

Türkiye seçim sonuçlarını, YSK Açık Veri Portalı'ndan, bir yapay zekâ asistanına (Claude, Cursor vb.) doğrudan sorulabilir hale getiren MCP sunucusu.

**Bu sürümde (dilim 1):** 14 Mayıs 2023 milletvekili genel seçimi, 14 Mayıs 2023 cumhurbaşkanı seçimi (1. tur) ve 28 Mayıs 2023 cumhurbaşkanı seçimi (2. tur); düzey Türkiye / il / ilçe.

### Önemli: sayılar HAM'dır

Araçlar YSK Açık Veri API'sinin sandık toplamlarını **ham** okur ve her yanıtta `data_label: "ham"` ile kaynak, indirme tarihi ve uyarılar verir. Milletvekili seçiminde ittifak işaretli oylar partilere **dağıtılmaz** (ayrı listelenir); bu yüzden parti oyları YSK'nın ilan ettiği toplamdan küçük olabilir (örnek: Hatay 2023'te AK Parti ham 286.568, YSK il PDF'inde ilan edilen 290.055). Bu paket resmî sonuç yerine geçmez; esas olan YSK'nın ilan ettiği sonuçtur.

### Veri ve lisans

Veri YSK'nındır. **Paket veri içermez**: ilk kullanımda sorduğunuz kısım sizin makinenizin önbellek dizinine indirilir (`TURKIYE_SECIM_CACHE_DIR` ile değiştirilebilir). YSK için açık bir lisans metni bulunamadığından veri bu depoda yayımlanmaz. Bkz. [VERI-LISANSI.md](VERI-LISANSI.md). Kod MIT lisanslıdır.

YSK'ya nazik davranılır: istekler arasında en az 0,5 sn, yerel önbellek, 15 sn zaman aşımı, `turkiye-secim-mcp/0.1` kullanıcı kimliği. `sonuc.ysk.gov.tr` (CAPTCHA'lı) kullanılmaz.

### Araçlar

| Araç | Ne yapar |
|---|---|
| `list_elections` | Kullanılabilir seçimler ve kimlikleri (`2023-05-14-mv`, `2023-05-14-cb`, `2023-05-28-cb`) |
| `search_place` | İl/ilçe arama; Türkçe karakter ve büyük-küçük harf duyarsız ("hatay", "ISKENDERUN", "urfa") |
| `get_results` | Türkiye / il / ilçe sonucu: kayıtlı seçmen, katılım, geçerli/geçersiz oy, parti veya aday oyları |
| `get_turnout` | Katılım ve sıralama (il düzeyi, ya da bir ilin ilçeleri) |

İlk ilçe araması, ilçe dizinini bir kez indirir (yaklaşık 90 küçük istek, ~1 dk); süre bütçesi dolarsa kısmi sonuç ve not döner, aramayı yineleyin.

### Örnek sorular

- "2023 milletvekili seçiminde Hatay'da katılım nasıldı, ilçe ilçe en düşük katılım hangisi?"
- "2023 cumhurbaşkanlığı 2. turda Türkiye genelinde kim kaç oy aldı?"
- "İskenderun'da 2023'te hangi parti ne kadar oy aldı?"

### Kurulum (yerel geliştirme)

Python ≥ 3.11 gerekir (FastMCP 4 şartı).

```bash
cd E:/AI/projeler/turkiye-secim-mcp
uv venv .venv
uv pip install -e ".[dev]"
.venv/Scripts/python.exe -m pytest        # ağsız testler
```

Yayımlandığında: `uvx turkiye-secim-mcp` (şu an yok, **yayın yapılmadı**).

#### Claude Code

```bash
claude mcp add turkiye-secim -- E:/AI/projeler/turkiye-secim-mcp/.venv/Scripts/python.exe -m turkiye_secim_mcp
# yayımlandıktan sonra: claude mcp add turkiye-secim -- uvx turkiye-secim-mcp
```

#### Claude Desktop (`claude_desktop_config.json`)

Yerel yol:

```json
{
  "mcpServers": {
    "turkiye-secim": {
      "command": "E:/AI/projeler/turkiye-secim-mcp/.venv/Scripts/python.exe",
      "args": ["-m", "turkiye_secim_mcp"]
    }
  }
}
```

Yayımlandıktan sonra (şimdilik çalışmaz):

```json
{ "mcpServers": { "turkiye-secim": { "command": "uvx", "args": ["turkiye-secim-mcp"] } } }
```

### Sınırlar (v0.1)

2023 genel seçimleri dışındaki seçimler, sandık düzeyi, seçimler arası karşılaştırma, ittifak oylarının dağıtılmış hali ve Türkiye geneli ilçe sıralaması sonraki sürümlerdedir. Türkiye düzeyinde kayıtlı seçmen/katılım yalnız yurt içi sandıkları kapsar (API yurt dışı seçmen sayısını o satırda vermiyor). Bu araç yorum üretmez, yalnız YSK sayılarını aktarır.

---

## English

An MCP server that lets an AI assistant (Claude, Cursor, ...) query Turkish election results from the YSK (Supreme Election Council) Open Data Portal.

**In this slice (v0.1, slice 1):** the 14 May 2023 parliamentary election and the 2023 presidential election (round 1 on 14 May, round 2 on 28 May); levels Turkey / province (il) / district (ilce).

### Important: figures are RAW

Tools read the YSK Open Data API's ballot-box totals as-is and label every response `data_label: "ham"` (raw) with source, download date and caveats. In the parliamentary election, alliance-marked votes are **not** distributed to parties (they are listed separately), so party totals can be lower than the YSK-declared ones (Hatay 2023: AK Parti raw 286,568 vs. 290,055 declared in the YSK province PDF). This package does not replace the official results; the results declared by YSK prevail.

### Data and licence

The data belongs to YSK. **The package bundles no data**: what you query is downloaded into your own user cache directory on first use (override with `TURKIYE_SECIM_CACHE_DIR`). No explicit licence text was found for YSK data, so data is not published in this repository. See [VERI-LISANSI.md](VERI-LISANSI.md). Code is MIT-licensed.

Polite client: at least 0.5 s between requests, local cache, 15 s timeout, `turkiye-secim-mcp/0.1` user agent. `sonuc.ysk.gov.tr` (CAPTCHA-protected) is never used.

### Tools

| Tool | Purpose |
|---|---|
| `list_elections` | Available elections and ids |
| `search_place` | Province/district lookup, case- and Turkish-character-insensitive |
| `get_results` | Results for Turkey / province / district: registered voters, turnout, valid/invalid votes, party or candidate votes |
| `get_turnout` | Turnout and ranking (provinces, or the districts of one province) |

### Install (local development)

Python >= 3.11 (FastMCP 4 requirement).

```bash
uv venv .venv
uv pip install -e ".[dev]"
.venv/Scripts/python.exe -m pytest   # offline tests
```

Claude Code: `claude mcp add turkiye-secim -- <path-to>/.venv/Scripts/python.exe -m turkiye_secim_mcp`.
Claude Desktop: see the JSON block in the Turkish section (replace the path; `uvx turkiye-secim-mcp` will work only after a release, which has **not** happened).

### Limits (v0.1)

Other elections, ballot-box level, cross-election comparison, distributed alliance votes and a nationwide district ranking come later. Turkey-level registered voters/turnout cover domestic ballot boxes only. The server reports numbers; it does not interpret them.
