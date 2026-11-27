# Framework düzeltmeleri ve doğrulama raporu

**288 test başarılı; 0 başarısız, 0 error, 0 skipped, 0 xfail.** İlk altyapıda
başarısız olan 36 testin assertion'ları değiştirilmeden bütün BUG-01–BUG-15
sorunları düzeltildi. Komşu routing davranışlarını korumak için 15 regression
senaryosu daha eklendi. Önceki kaynak incelemesi ve reproducer eşleştirmeleri
[ilk teknik raporda](TECHNICAL_REPORT.md) korunuyor.

`src/main.py` değiştirilmedi. Dosyada görevin başında bulunan kullanıcı
editlemeleri korundu ve başlangıç/son SHA-256 değerleri eşleştirildi. Package
version (`0.0.6`), runtime bağımlılığı ve Python metadata iddiası değiştirilmedi.
Commit, push, merge veya remote ayar değişikliği yapılmadı.

## Düzeltilen davranışlar

| Alan / dosya | Değişiklik | İlgili bulgular |
| --- | --- | --- |
| `UIManager.py` | Bütün UIComponent ağaçlarında recursive hit testing; her seviyede enabled/visible ve ancestor clip kontrolü. Z-index eşitliğinde son eklenen child öncelikli kalır. | BUG-01, BUG-03, BUG-08 |
| `UIManager.py` | Focus mousedown dispatch'ten önce verilir. Geçersiz, detached veya modal dışında kalan focus/capture temizlenir; mouseup'ta güncel availability ve clip yeniden kontrol edilir. Callback öncesinde capture bırakılır; callback'in yaptığı state değişiklikleri ezilmez. | BUG-02, BUG-04, BUG-05, BUG-09, BUG-13 |
| `UIManager.py` | Modal root bir kez seçilir; recursion sırasında child listesi değiştirilmez. KEYDOWN ve KEYUP focused, uygun component'a iletilir. | BUG-06, BUG-07 |
| `UIManager.py` | İlk tree binding'i de component'ın mevcut recursive attachment hook'unu kullanır. | BUG-11 |
| `UIComponent.py` | Sol/üst dahil, sağ/alt hariç rectangle sınırları. Çizimle aynı clip politikasını routing'e taşıyan protected hook. | BUG-03, BUG-14 |
| `Button.py`, `Select.py`, `Loading.py` | Sahibi tarafından çizilen dekoratif Text child'ları pointer hedefi olmaz; label üzerine click sahibine gider. | Genel tree recursion düzeltmesinin mevcut widget davranışını koruması |
| `TextInput.py` | Focus/blur caret ve drag durumunu yönetir; blur multi-click zincirini sıfırlar. Home/End, Shift selection ve Ctrl/Meta ile document sınırları desteklenir. Invisible input event/çizim almaz. | BUG-04, BUG-09, BUG-10, BUG-15 |
| `CodeEditor.py` | Invisible olduğunda subclass draw da hemen döner. | BUG-10 |
| `Text.py` | Text ve font setter'ları render, size, rect ve absolute_rect'i birlikte günceller. Ölçü değişince parent layout invalidate edilir; font güncellemesi text rengini korur. | BUG-12 |
| `Layout.py` | Collapsible hit alanı gerçek animated layout yüksekliğini kullanır. Child clip çizilen body alanıyla aynıdır; kapalı içerik click çalmaz. Modal subtree için draw'daki body-clip istisnası routing'de de korunur; dış viewport sınırı geçerlidir. | BUG-03 için gerçek demo düzeninde doğru clipping |

Constructor imzaları veya mevcut public metotların çağrılma biçimleri
değiştirilmedi. Eklenen yardımcılar protected/internal'dır. Var olan public
focus ve clip hook'ları TextInput/CollapsibleContainer tarafından override edilir.

## Test sonuçları

| Katman | Önce başarılı / toplam | Sonra başarılı / toplam |
| --- | ---: | ---: |
| Altyapı | 14 / 14 | 14 / 14 |
| Unit | 101 / 108 | 108 / 108 |
| Interaction | 111 / 117 | 117 / 117 |
| Integration | 11 / 13 | 13 / 13 |
| Regression | 0 / 21 | 36 / 36 |
| **Toplam** | **237 / 273** | **288 / 288** |

Yeni `regression/test_routing_fix_edges.py` testleri collapsed body'nin arka
plandaki düğmeye click çalmamasını, nominal rect'ten daha yüksek expanded
content'i, section dışına açılan dropdown'u, dış viewport clip'ini, clip dışında
release'i, gizlenen/disabled input'un hover/focus/drag temizliğini, callback ile
modal açılmasını, dolu input'lar arasında ilk click ile caret yerleşimini,
Home/End selection sınırlarını ve Text resize sonrası layout reflow'u kapsar.

Gerçek ortam: macOS arm64, Python 3.12.4, Pygame 2.6.1, pytest 8.4.2,
pytest-cov 6.3.0, coverage 7.17.5. SDL video/audio driver'ları dummy'dir.

```bash
.venv/bin/python -m pytest --cov=pygame_widget_kit --cov-report=term-missing --cov-report=xml --cov-report=json --cov-report=html --junitxml=test-results.xml -q
.venv/bin/python -m pytest -p tests.helpers.order --test-order=reverse --junitxml=test-results-reverse.xml -q
.venv/bin/python -m pytest -p tests.helpers.order --test-order=shuffle --test-seed=20261127 --junitxml=test-results-shuffle.xml -q
```

Normal, ters ve sabit seed ile karıştırılmış sıra sonuçları aynı test kimlikleri
üzerinden karşılaştırılır. Ayrıntılı lokal log'lar `/tmp/pygame-widget-fixed-coverage.log`,
`/tmp/pygame-widget-fixed-reverse.log`, `/tmp/pygame-widget-fixed-shuffle.log`
konumundadır. İlk düzeltme öncesi gerçek çalıştırma
`/tmp/pygame-widget-before-fixes.log` içindedir: 237 başarılı, 36 başarısız.

## Coverage

- Satır/statements: **3027 / 4001 = %75,66**.
- Branch: **880 / 1430 = %61,54**.
- Birleşik line+branch: **%71,94** (terminalde %72).
- Zorunlu minimum eşik ve kapsam dışı bırakılmış satır yoktur.

Raporlar: `coverage.xml`, `coverage.json`, `htmlcov/index.html` ve
`test-results.xml`. TextInput dosyasındaki eski public olmayan `__TextInput`
implementasyonu da ölçüme dahildir; aktif sınıfın tek başına oranı olarak
okunmamalıdır. OS dialog/clipboard process'leri gerçek ortamda çalıştırılmaz.

## main.py analizi ve tek tıklama gözlemi

Demo `pygame.event.get()` sonucunu her frame bir kez tüketiyor ve event'leri
bir kez `UIManager.handle_event()` metoduna iletiyor. Callback binding'lerinde
genel bir çift click şartı, rastgelelik veya event tüketen ikinci döngü bulunmadı.
Input callback'inde kullanıcı tarafından `get_value()` kullanımına geçilmiş;
bu değişiklik korundu.

Framework'te gözlenen belirgin ilgili nedenler:

1. Önceki manager mousedown'u focus vermeden önce gönderiyordu. Focus'u olmayan
   TextInput caret/selection işlemini atlıyor; ilk click yalnız focus verirken
   sonraki click konumu işliyordu. Bu deterministik bir sıra hatasıydı ve düzeltildi.
2. Demo collapsed section, scroll ve clipping'i yoğun kullanıyor. Çizilmeyen
   content'in hit testing'e girmesi yanlış widget'ın click/focus almasına yol
   açabiliyordu. Routing artık gerçek clip ve collapsed body sınırını uygular.
3. CollapsibleContainer çizimde sabit rect yüksekliği yerine dinamik layout
   yüksekliğini kullanıyor. Routing artık aynı yüksekliği kullanır; dropdown'un
   çizimdeki body clip istisnası da korunur.

Ayrıca main döngüsü event'leri ilk `root.draw()` çağrısından **önce** işliyor;
layout hesapları draw sırasında gerçekleştiği için ilk paint'ten önce gelen
click eski başlangıç koordinatlarıyla karşılaşabilir. Main değiştirilmedi;
framework'ün tüm layout aşamasını başka yere taşıyan bir refactor yapılmadı.
Sol kolon scrollable değil, içeriği viewport'tan yüksek olabiliyor; alttaki
kontroller clip dışında kalabilir. Progress control satırında beş adet 90px
düğme ve dört adet 8px boşluk toplam 482px olup 360px satırı aşar; son
kontrollerin clip edilmesi demo yerleşimi kaynaklıdır. Bunlar yeniden açılışta
rastgelelik kanıtı değildir ve main üzerinde düzeltme yapılmadı.

Gerçek `src/main.py` fonksiyonu headless ortamda dört kez başlatıldı. Başlangıç
mouse konumları `(0, 0)`, `(450, 360)`, `(100, 150)`, `(899, 719)` idi. Kontrol
script'i yalnız SDL event/time/input sınırlarını kontrol etti; framework event
routing'i değiştirilmedi. Bir ilk draw'dan sonra aşağıdaki tek-click dizisi her
başlatmada geçti:

- Input'a bir click, `Hi` yazma ve Set label düğmesine bir click: `Label: Hi`.
- Selection section header'ına bir click ve animasyonun kontrollü ilerlemesi.
- Standard Button'a bir click: sayaç tam 1.
- Toggle'a bir click: state ON ve label `Toggle: ON`.

Lokal kontrol script'i `/tmp/pygame-widget-demo-smoke.py` konumundadır.
Fiziksel pencere, masaüstü mouse/keyboard otomasyonu veya OS window activation
kullanılmadı. Bu sonuç native pencere focus/activation koşullarındaki başlangıç
şikâyetinin kesin çözüldüğü iddiası değildir; kullanıcı aynı main ile yeniden
gözlemleyebilir.

## Paketleme ve kalan sınırlar

Wheel ve sdist yeniden build edilerek `scripts/check_distribution.py` ile
kontrol edilir; test dosyaları dağıtıma dahil edilmez ve tek runtime bağımlılığı
Pygame kalır. Test araçları `requirements-test.txt` üzerinden geliştirme
ortamına kurulur. Version değiştirilmedi, artifact yayınlanmadı.

Python `>=3.7` iddiasının builtin generic anotasyonlarıyla uyuşmaması ayrı bir
metadata/uyumluluk konusudur ve bu düzeltmelerde değiştirilmedi. Ubuntu CI,
başka Python/Pygame sürümleri ve native window focus kaybı henüz lokal
çalıştırma kapsamında değildir. TextInput scrollbar thumb/köşe etkileşimleri,
word navigation/deletion, uzun undo history sınırları ve context-menu paste
matrisini genişletme alanları önceki teknik raporda kayıtlıdır.
