# Kurallar: workflow

Tüm kanallarda ve her oturumda geçerli genel çalışma, ajan süreci ve izolasyon kuralları. Yeni onaylı kurallar `brain/candidates.md` veya açık kullanıcı talimatı üzerinden eklenir.

Biçim örneği (kod çiti içi ayrıştırılmaz):

```markdown
## R-099
- durum: active
- alan: workflow
- kural: Örnek genel çalışma kuralı metni.
- gerekce: Neden bu kuralın konduğu ve hangi sorunu çözdüğü.
- kaynak: kullanici-yonergesi
- kanit: groups/ornek/episodes/001-ilk/qa.md
- aday: C-001
- olusturma: 2026-12-07
- onay: 2026-12-07
- guncelleme: 2026-12-07
- yerine_gecer: ""
- yerine_gecen: ""
- etiketler: [surec, onay]
```

## R-004
- durum: active
- alan: workflow
- kural: Varsayım yasağı ve mevcut varlık inceleme. Mevcut dosyalar, görseller, videolar ve yayın kayıtları incelenmeden kanal kimliği veya format uydurulmaz. Hedef kitle, görsel stil, ses kaynağı veya içerik formatı konusunda yeterli bilgi yoksa doğrudan varsayım yapılmaz; seçenekler gerekçeleriyle kullanıcıya sunulup onay alınır.
- kaynak: kullanici-yonergesi
- kanit: studio-varsayilan
- aday: doğrudan-onay
- onay: 2026-12-06
- guncelleme: 2026-12-07
- yerine_gecer: ""
- yerine_gecen: ""
- etiketler: [surec, varsayim-yasagi, onay]

## R-006
- durum: active
- alan: workflow
- kural: Ortak beyin ile kanal kimliklerinin kesin ayrımı. `brain/` ve `brain/research/` yalnızca kanal-bağımsız genel yöntemleri, araştırmaları ve kalite standartlarını taşır. Bir grubun anlatım dili, mizahı, hedef kitlesi, görsel kimliği veya platform stratejisi asla başka bir gruba taşınmaz; gruplar birbirinin dosyalarına doğrudan bağımlılık kurmaz.
- kaynak: kullanici-yonergesi
- kanit: studio-varsayilan
- aday: doğrudan-onay
- onay: 2026-12-06
- guncelleme: 2026-12-07
- yerine_gecer: ""
- yerine_gecen: ""
- etiketler: [izolasyon, mimari, brain]
