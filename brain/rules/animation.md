# Kurallar: animation

Onaylı sahne ve animasyon kuralları. Yeni onaylı kurallar `brain/candidates.md` üzerinden eklenir.

## R-007
- durum: active
- alan: animation
- kural: Yön değiştiren 2D karakter rig'lerinde başlangıç pozu yön parametresi (facing) ile sürekli poz yön durumu (turn) ayrı ele alınır; dirsek ve diz bükülme işaretleri sahne koduna dağıtılmadan mevcut yön durumundan tek merkezi eklem çözümleyicisinde türetilir ve kafa/göz yönüyle senkronize tutulur (yukarı-el veya mutlak el hedefi gibi bilinçli istisnalar yalnızca bu merkezde yönetilir).
- gerekce: Ortak 2D rig çözümleyicisinde yön dönüşü eklem terslenmesi ve kafa-gövde uyumsuzluğunu önlemek
- kaynak: retro
- kanit: studio-varsayilan
- aday: studio-varsayilan
- olusturma: 2026-12-04
- onay: 2026-12-07
- guncelleme: 2026-12-07
- yerine_gecer: 
- yerine_gecen: 
- etiketler: [animasyon, rig-2d, yon]

## R-010
- durum: active
- alan: animation
- kural: Çok çekimli bölümlerde ana görsel motifin durumu (örneğin kaç pencerenin aydınlık olduğu) her çekimin başında durum çizgisi olarak yazılır.
- gerekce: Çok çekimli bölümlerde ana görsel motif sürekliliğini korumak
- kaynak: retro
- kanit: studio-varsayilan
- aday: studio-varsayilan
- olusturma: 2026-11-26
- onay: 2026-12-07
- guncelleme: 2026-12-07
- yerine_gecer: 
- yerine_gecen: 
- etiketler: [animasyon, sureklilik, motif]
