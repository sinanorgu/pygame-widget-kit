# İlk kaynak analizi ve teknik bulgular (düzeltme öncesi)

**Güncel durum:** aşağıdaki BUG-01–BUG-15 bulguları sonraki production
düzeltmesinde giderildi; eski başarısız testler korunarak yeşile döndü.
Güncel test sonuçları, uygulanan değişiklikler ve `main.py` analizi
[sonuç raporunda](REPORT.md). Aşağıdaki kaynak açıklamaları ve başarısızlık
sayıları ilk test altyapısının düzeltme öncesi durumunu kaydeder.

Bu rapor ilk test altyapısı görevi sırasında incelenen bütün
`src/pygame_widget_kit/` modüllerini ve testlerle yeniden üretilen mevcut
problemleri kapsar. Production kodunda düzeltme yapılmadı. `BUG-xx` numaraları
yerel rapor kimlikleridir; GitHub issue açılmadı veya varmış gibi numara verilmedi.

## Component tree, koordinatlar ve routing

`UIComponent.add_child()` parent'ı atar, manager referansını bütün alt ağaca
aktarır ve absolute rectangle'ları günceller. `rect` parent'a göre relatif,
`absolute_rect` ekran koordinatıdır. `set_pos()` alt ağacı yeniden hesaplar.
Doğrudan `rect` değiştiren istemciler `update_absolute_rect()` çağırmalıdır;
layout sınıfları bunu kendileri yapar.

`Widget`, UIComponent'in hafif container alt sınıfıdır. `UIManager.hit_test()`
yalnızca `Widget` çocuklarında rekürsiyon yapar. Diğer child'larda rectangle ve
visibility kontrolüyle hemen dönmesi, genel component tree ile routing arasında
bir fark oluşturur. Button'ın dekoratif Text child'ına yapılan click mevcut
tasarımda Button'a ulaşır; bu beklenen kullanıcı davranışı testlerde korunur.
Gelecekte genel recursion düzeltilirken dekoratif child event targeting politikası
da açık tanımlanmalıdır.

Drawing artan z-index sırasındadır. Hit testing azalan sıradadır; aynı z-index'te
son eklenen child kazanır. Container alt ağaçlarının stacking sırası parent'ın
sırasına bağlıdır; tüm ağaç tek bir global z-index listesine indirgenmez.

Sol mousedown target'ı active yapar, event'i gönderir ve sonra focus aktarır.
Motion, capture sürerken active target'a iletilir. Sol mouseup active target'a
gider; konum target rectangle'ındaysa `on_click()` çağrılır ve capture temizlenir.
Right click target'a mousedown gönderir ve focus verebilir; sol click callback'ini
çalıştırmaz. Motion bütün hover flag'lerini temizleyip tek hedefi hovered yapar.
Keyboard routing şu anda yalnız KEYDOWN ve `manager.focused` üzerinden yapılır.

Modal, pointer event'lerinin başlangıç root'unu değiştirir. Select seçenekleri
body'nin altında child olarak yaşar; kapalıyken invisible, açıkken görünürdür.
Dışarı click dropdown'u kapatır ve aynı click arka plandaki widget'a geçirilmez.
TextInput context menu de root'a geçici bir Widget ekleyip modal yapar.

Wheel event'i pointer altındaki target'ın en yakın `scrollable` ancestor'ına
gider. Hem MOUSEWHEEL hem legacy button 4/5 test edilir. TextInput scrollable
olduğu için wheel'in dış layout'a aktarılmasını kendisi durdurur; bu görev
boundary'de scroll chaining politikası tanımlamaz.

## İncelenen widget'lar

| Modül | Public davranış ve test stratejisi |
| --- | --- |
| UIComponent / Widget | Tree, manager yayılımı, coordinates, focus hooks, visibility/enabled, z sırası, çizim clip'i. |
| UIManager | Hit testing, capture, focus/hover, modal, key routing, scroll ancestor seçimi ve update. |
| Button | Partial ile bound callback argümanları; mouse press/release ve dekoratif text child. ChooseFileButton ayrıca Tk ve multiprocessing içerir. |
| ToggleButton | İdempotent setter, toggle callback, knob_progress için keyed animation. |
| Select | `selected_value`, `set_value`, `open/close/toggle`, seçenek child'ları ve modal. Public bind adı mevcut haliyle `bind_on_option_chance`. |
| Radio | String option listesi, `selected_index`, `get_value/set_index`, tek seçim. Option click index'i değiştirir. |
| Slider | Clamp, eşit limitler, value-change callback. `draw()` active olduğunda global mouse konumundan drag başlangıcı/değeri hesaplar. |
| Text / TextArea | Text/font setter'ları ve ölçüm; TextArea multiline görüntüleme, word wrap ve padded clipping. TextArea editable değildir ve scroll API'si yoktur. |
| TextInput | Aktif public sınıf multiline'dır; tuple caret/selection, public getter/setter/insert, undo/redo, filter, clipboard, context menu, wheel ve scrollbar implementasyonu bulunur. Aynı dosyadaki `__TextInput` eski, public olmayan ayrı bir sınıftır. |
| CodeEditor | TextInput'tan kalıtım, keyword/token stilleri ve render cache, prefix/cursor bilgisiyle autocomplete provider hook'u; açılır completion UI'si yoktur. |
| Animation | Easing, property/angle interpolation, delay, pause/resume/cancel, keyed replacement, callback ve delta-time update. |
| Layout | VBox/HBox hizalama, padding/spacing, dirty layout, nested coordinates, scroll viewport, smooth scroll, scrollbar capture ve collapsible yüksekliği/animasyonu. |
| ProgressBar | Clamp/range/increment, value callback, animated display_value, dört bar tipi ve tekrar eden shimmer. |
| Loading | Start/stop/auto_start, AngleAnimation ile tekrar eden rotation, text/layout height ve 20 icon tipi. |
| __init__ | Public modüllerin eager wildcard export'u; optional OS bağımlılıkları da import sırasında yüklenir. |

## Draw sırasında değişen state ve dış bağımlılıklar

Slider `draw()` içinde `pygame.mouse.get_pos()` okur. Layout draw sırasında
layout/absolute coordinates, smooth-scroll ve scrollbar geometry günceller.
TextInput ve CodeEditor draw sırasında wall clock'a bağlı caret blink ilerletir.
ProgressBar/ToggleButton/Loading animasyonları `UIManager.update(dt)` üzerinden
ilerler. Loading çiziminde text konumu yeniden hesaplanır.

Sürücü, gerçek event dispatch'ten önce `pygame.mouse.get_pos/get_pressed` ve
`pygame.key.get_mods` için paylaşılan InputState'i günceller. FakeClock
TextInput modülünün `time` referansını ve `pygame.time.get_ticks` fonksiyonunu
kontrol eder. Böylece queue'ya sentetik event koymanın SDL'nin gerçek input
state'ini değiştirmemesi bir test açığı oluşturmaz. Hiçbir UIManager/widget event
metodu mock'lanmaz.

Font/display/audio initialization gerçek dummy SDL üzerinden çalışır. TextInput
constructor'ı global key repeat değiştirir; fixture test öncesi/sonrası repeat'i
sıfırlar. Clipboard SDL scrap sınırında bellekle değiştirilir; macOS
`pbcopy/pbpaste` adaptörleri izole edilir. Process-wide `subprocess` ve `time`
modülleri değiştirilmez.

## Testlerle doğrulanmış problemler

Son çalıştırmada aşağıdaki 15 problem, birden fazla katmanda toplam 36
başarısız test üretmiştir. Her satırda reproducer dosyası ve somut gözlem vardır.
Test adları ilgili dosyalarda açıklayıcıdır; `BUG-xx` docstring'leri doğrudan
aranabilir. Framework davranışını değiştirmek bu görevin kapsamında değildir.

| ID | Reproducer / event dizisi ve gözlem | Kaynak neden | Başarısız test |
| --- | --- | --- | ---: |
| BUG-01 | [Routing regression](regression/test_event_routing.py): disabled Button'a down/up callback çalıştırıyor. Unit testlerinde disabled leaf/parent hit oluyor; interaction'da Button/Select/Slider/TextInput focus alıyor; integration'da callback ile disabled edilen Button yine çalışıyor. | `UIManager.hit_test`: non-Widget child dalı `enabled` kontrol etmiyor. | 8 |
| BUG-02 | [Routing regression](regression/test_event_routing.py): Button içinde down → `visible=False` veya `enabled=False` → aynı noktada up; callback yine çalışıyor. | Mouseup captured target'ın güncel erişilebilirliğini kontrol etmeden `on_click` çağırıyor; Button callback'inde ek guard yok. | 2 |
| BUG-03 | [Integration](integration/test_user_flows.py) ve [regression](regression/test_event_routing.py): çizimde clip edilen parent dışındaki child bölgesine move/down/up; hover veya callback oluşuyor. | Hit testing ancestor clip rectangle'larını hesaba katmıyor. | 2 |
| BUG-04 | [Routing regression](regression/test_event_routing.py): initial text'in başına ilk click → typing metni sona ekliyor; ilk mousedown ile drag seçim oluşturmuyor. | Manager mousedown'u focus vermeden önce gönderiyor; TextInput focused değilken caret/selection bölümünden önce dönüyor. | 2 |
| BUG-05 | [Routing regression](regression/test_event_routing.py): input focus + typing → public `Select.open()` → typing; arka plandaki input değişiyor. | Keyboard dispatch modal subtree kontrolü yapmıyor. | 1 |
| BUG-06 | [Routing regression](regression/test_event_routing.py): nested Widget içeren modal → pointer move/click; `RecursionError`. | Her recursive hit test seviyesinde çocuk listesi tekrar `modal.children` ile değiştiriliyor. | 1 |
| BUG-07 | [Unit](unit/test_manager.py) ve [regression](regression/test_event_routing.py): focused custom component'a key down/up; yalnız down ulaşıyor. | UIManager KEYUP dalı içermiyor. | 2 |
| BUG-08 | [Unit](unit/test_manager.py) ve [regression](regression/test_event_routing.py): genel UIComponent içindeki leaf'e click; parent hedef oluyor, leaf callback almıyor. | Recursion yalnız `isinstance(child, Widget)` için var; `UIComponent.add_child` ağacı genel olarak destekliyor. | 2 |
| BUG-09 | [Routing regression](regression/test_event_routing.py): descendant input'a focus/typing → ancestor invisible veya disabled → typing; input değişmeye devam ediyor. | Keyboard routing ancestor availability doğrulamıyor. | 2 |
| BUG-10 | [Render regression](regression/test_rendering_and_state.py): TextInput veya CodeEditor invisible → frame; background üzerinde yazı çiziliyor. | Base `draw` dönüşü subclass `draw` akışını durdurmuyor; subclass visibility guard'ı yok. | 2 |
| BUG-11 | [State regression](regression/test_rendering_and_state.py): auto-start spinner root'a eklenir → UIManager oluşturulur → 0.5 saniye update/frame; angle 90 yerine 0. Manager'dan sonra ekleme pozitif testte çalışır. | İlk `_bind_manager` binding'i `_set_ui_manager_recursive` widget hook'unu kullanmıyor. | 1 |
| BUG-12 | [State regression](regression/test_rendering_and_state.py): nested Text için `set_text` → `size` büyüyor fakat `rect` ve `absolute_rect` boyutları eski kalıyor. | Text setter render/size güncelliyor, component geometry güncellemiyor. | 1 |
| BUG-13 | [State regression](regression/test_rendering_and_state.py): first down → second target down (yinelenmiş basış event'i) → second up; first.active True kalıyor. | Yeni capture eski target'ın active flag'ini temizlemiyor. | 1 |
| BUG-14 | [Unit](unit/test_component.py) ve [regression](regression/test_event_routing.py): sol/üst görünür kenar pikseline click hit olmuyor. | `is_in_rect` alt sınırda `<` kullanıyor; Pygame half-open rectangle sözleşmesindeki `<=` yok. | 5 |
| BUG-15 | [Interaction](interaction/test_text_input.py) ve [regression](regression/test_event_routing.py): typing → left → Home/End → typing; imleç yerinde kalıyor, karakter araya giriyor. | Aktif TextInput KEYDOWN mantığında Home/End implementasyonu yok. | 4 |
| **Toplam** | | | **36** |

BUG-14 için beklenen sınır sözleşmesi sol/üst dahil, sağ/alt hariçtir;
[Pygame Rect dokümanı](https://www.pygame.org/docs/ref/rect.html#pygame.Rect.collidepoint)
bu koordinat yaklaşımını açıklar. Bu sözleşme testlerde açıkça isimlendirilmiştir.
BUG-13 normal bir fiziksel click'in değil, yinelenmiş press event dizisinin
state tutarlılığı problemidir; kapsamı bundan geniş yorumlanmamalıdır.

## Python uyumluluğu

`requires-python = ">=3.7"` korunmuştur. Ancak UIComponent constructor'ında,
Select/Radio option anotasyonlarında ve CodeEditor.HighlightStyle alanında
ertelenmeden değerlendirilen builtin generic anotasyonları vardır. Python
3.7/3.8'de örneğin `tuple[int, int, int]` import sırasında TypeError üretir.
Bu statik kaynak bulgusu en az Python 3.9 gereksinimi gösterir; tam 3.9 runtime
uyumluluğunu kanıtlamaz. Animation modülündeki `| None` anotasyonları
`from __future__ import annotations` ile ertelenmiştir ve aynı durum değildir.

Bu ortamda yalnız Python 3.12.4 bulunduğu için 3.7/3.8/3.9 interpreter'larında
runtime denemesi yapılmadı. CI 3.12 seçimi gerçekte lokal doğrulanan sürüm
ailesine dayanır. Ayrı `requirements-test.txt` dosyasının alt sürüm sınırları
metadata iddiasına uygun eski pytest/pytest-cov sürümlerinin çözülmesine izin verir; production import
problemini gizlemez. Metadata düzeltmesi veya annotation ertelemesi ayrı,
onaylanmış bir production değişikliği olmalıdır.

## Test edilebilirlik ve henüz kapsanmayan alanlar

Mevcut public API ile headless fonksiyonel testler mümkündür; production
değişikliğini zorunlu kılan bir engel bulunmadı. Şu tasarım noktaları bakım
maliyetini artırır:

- Merkezi input/time adaptörü yoktur. Slider, layout ve text editörleri farklı
  global fonksiyonları ve farklı update/draw yollarını kullanır; testlerde
  kontrollü monkeypatch gerekir.
- UI state erişilebilirlik politikası hit testing, keyboard ve capture release
  arasında ortak değildir. Bir noktadaki guard düzeltmesi diğer routing
  hatalarını kendiliğinden çözmez.
- Scroll position ve scrollbar geometry için public getter yoktur. Testler
  private offset'e assertion yazmak yerine child absolute position veya scroll
  sonrası caret mapping'i kullanır. TextInput'un yatay/dikey scrollbar thumb
  drag ve scrollbar köşesi etkileşimleri henüz özel testle kapsanmadı; layout
  scrollbar drag/release ise kapsandı.
- Sistem fontları platforma göre değişebilir. Seçim koordinatları font metrikleri
  üzerinden üretilir; görsel font görünümü ve exact glyph rendering sınanmaz.
- Public olmayan `__TextInput` eski implementasyonu dosyada hâlâ çalıştırılabilir
  kod olarak bulunur; public TextInput testleri onu işletmez. Coverage'dan
  çıkarılmadı ve oranı aşağı çekiyor. Silinmesi/refactor edilmesi önerisi bu
  görevde uygulanmadı.
- Button modülü eager `tkinter` import ediyor. Tk bulunmayan Python kurulumu
  paket import'unu engelleyebilir. ChooseFileButton'ın gerçek OS dialog'u ve
  multiprocessing akışı bu headless pakete dahil değil; gerekli görülürse OS
  adaptörleri mock'lanarak ayrı sözleşme testleri eklenebilir. Fiziksel dialog
  otomasyonu kullanılmamalıdır.
- OS clipboard process'lerinin başarı/başarısızlık yolları ve SDL clipboard
  initialization failure yolları test edilmez; kullanıcıya görünen copy/cut/paste
  gerçek widget mantığıyla test edilir.
- TextInput'ta double/triple click, word navigation/deletion, modifier+mouse
  selection, çok uzun undo history sınırları ve context-menu paste henüz ayrı
  matrisle kapsanmadı. Ctrl/Meta copy/cut/paste, Shift+arrow selection,
  multiline edit, undo/redo ve context-menu copy kapsandı.
- SDL TEXTINPUT/IME, oyun kumandası, touch, pointer capture'ın pencere focus
  kaybındaki durumu ve scroll boundary chaining için sözleşme eklenmedi.
- CodeEditor autocomplete bir provider hook'udur; popup listesi veya completion
  kabulü public API'de yoktur. TextArea statik multiline görüntüleyicidir;
  editable/scrollable olduğu varsayılarak sahte test yazılmadı.
- Ubuntu CI, başka OS/Python sürümleri ve Pygame'in minimum 2.0.0 sürümü bu lokal
  ortamda çalıştırılmadı. Matrisin genişletilmesi ayrı doğrulama gerektirir.

Önerilen sıra: önce BUG-01/02/03/04 ve modal recursion/routing problemleri,
ardından klavye/visibility/binding sorunları için ayrı production değişiklikleri;
Python metadata kararı; sonrasında eksik input köşeleri ve OS/Python matrisi.
Bu düzeltmelerde mevcut testler aynen yeşile dönmelidir; bilinen hatalar
skip/xfail ile listeden çıkarılmamalıdır.
