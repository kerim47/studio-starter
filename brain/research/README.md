# Ortak Araştırma Havuzu (`brain/research/`)

Bu klasör; tüm AI ajanlarının ve üretim oturumlarının ortaklaşa yararlanabileceği, **kanal kimliğinden bağımsız** ham araştırma havuzudur (`R-006`).

## Kurallar
1. Burada yalnızca doğrulanmış olgular (`[D]`), insan gözlemleri ve telif/hak notları saklanır.
2. Herhangi bir kanalın hitap biçimi, mizahı, hedef kitlesi, görsel dili veya `groups/<slug>/` klasör yolu buraya **yazılmaz**; her kanal kendi üslubunu `groups/<slug>/GROUP.yaml` ve `BRAND.md` dosyasından alır.
3. Yeni araştırma CLI üzerinden `draft` veya `partial` olarak açılır (`new-research` boş şablonu doğrudan `verified` açmaya izin vermez):
   ```bash
   python3 core/cli/studio.py new-research <konu-slug> \
     --topic "<Konu Başlığı>" \
     --verification draft \
     --source "<Birincil Kaynak>" \
     --tags "tarih,kultur"
   ```
4. **`verified` Olma Şartları (`validate.py` denetler):**
   - `sources` listesinde yer tutucu (`eklenecek`, `TODO`, `TBD`, `[V]`) içermez; her kaynak geçerli bir URL (`http://` / `https://`) veya `[D: ...]` kaynak kimliği taşır.
   - Frontmatter'da `verified_at` (`YYYY-MM-DD`) ve `verified_by` (doğrulayan rol/kişi) alanları doldurulur.
   - Dosya gövdesinde en az bir gerçek `[D: ...]` doğrulanmış olgu bulunur.
5. Dosya adı: `YYYY-MM-DD-<konu-slug>.md`.
