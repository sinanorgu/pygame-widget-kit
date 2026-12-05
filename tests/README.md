# Fonksiyonel testler

Bu paket gerçek Pygame event'lerini `UIManager.handle_event()` üzerinden işler.
Testler fiziksel ekran, mouse, klavye veya işletim sistemi clipboard'u gerektirmez.
FPS, benchmark, screenshot kaydetme veya screenshot karşılaştırma testi yoktur.
Clipping/visibility testlerindeki birkaç piksel ve düz renk kontrolü yalnızca
çizimin izin verilen bölgeden dışarı taşmamasını doğrular.

## Kurulum ve Python uyumluluğu

Repository kökünde:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e . -r requirements-test.txt
```

Windows PowerShell'de aktivasyon: `.venv\Scripts\Activate.ps1`.
`pytest`, `pytest-cov` ve dağıtım kontrolünde kullanılan `build` yalnızca
`requirements-test.txt` geliştirme dosyasındadır; package dependency/extra
olarak ilan edilmez ve normal kuruluma eklenmez.
Üst sürüm sınırları pytest 8 ve pytest-cov 6 ailesinde kalır. Pip, kullandığınız
Python'a uygun dağıtımı dependency'lerin `Requires-Python` bilgisine göre seçer.
[Pytest sürüm tablosu](https://docs.pytest.org/en/stable/backwards-compatibility.html#python-version-support)
7.4 için Python 3.7+, 8.0–8.3 için 3.8+, 8.4 için 3.9+ belirtir.

**Mevcut metadata `>=3.7` iddiası sorunludur.** Production modüllerindeki
ertelenmemiş `tuple[...]` / `list[...]` anotasyonları Python 3.7/3.8'de import'u
engeller. Metadata iddiası değiştirilmedi. Lokal
doğrulama Python 3.12.4 üzerindedir; CI başlangıç matrisi Python 3.12/Ubuntu'dur.
3.9'un tüm davranışlar için doğrulandığı iddia edilmez. Ayrıntılar:
[teknik rapor](TECHNICAL_REPORT.md#python-uyumluluğu).

## Çalıştırma

```bash
# Bütün testler; mevcut framework hataları varsa exit code 1 beklenir.
python -m pytest

# Bir dosya
python -m pytest tests/interaction/test_buttons.py

# Bir fonksiyon
python -m pytest tests/interaction/test_buttons.py::test_left_click_calls_callback_exactly_once_with_bound_arguments

# Bir test katmanı / anahtar kelime
python -m pytest -m unit
python -m pytest -m interaction
python -m pytest -m integration
python -m pytest -m regression
python -m pytest -k slider

# Fixture ve sürücü altyapısını ayrı doğrulama
python -m pytest tests/test_infrastructure.py
```

SDL video/audio driver'ları `conftest.py` içinde Pygame ve framework import'undan
önce koşulsuz `dummy` yapılır. Başka pytest plugin'leri Pygame'i erkenden
başlatıyorsa environment değişkenlerini process başlamadan da verin:

```bash
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy python -m pytest
```

## Mimari

```text
tests/
├── conftest.py                  # Test başına SDL, display, input, clock, clipboard
├── test_infrastructure.py      # İzolasyon ve sürücünün kendi sözleşmeleri
├── helpers/
│   ├── driver.py               # UIDriver, InputState, FakeClock, widget_center
│   ├── components.py           # EventProbe: gerçek public lifecycle hook'ları
│   ├── cases.py                # Paylaşılan karakter filtreleme örnekleri
│   └── order.py                # İsteğe bağlı ters/karışık sıralama plugin'i
├── unit/                       # İzole public metot / component sözleşmeleri
├── interaction/                # Tek widget'a gerçek event dispatch ve frame
├── integration/                # Birden fazla widget içeren kullanıcı akışları
└── regression/                 # Doğrulanmış bug'ların küçük reproducer'ları
```

Katman marker'ları dizinden otomatik atanır. `EventProbe`, framework'ün
desteklediği `UIComponent` genişletme noktalarını kullanır; routing veya widget
logic mock'lanmaz. Callback'ler `unittest.mock.Mock` ile doğrulanır.

Fixture'lar function scope'tadır. Her test öncesi SDL yeniden başlatılır, dummy
display surface oluşturulur, repeat ve event queue temizlenir. Teardown queue'yu
boşaltır, repeat'i kapatır ve `pygame.quit()` çağırır. Her test yeni root,
UIManager ve AnimationManager alır. Global input, zaman ve clipboard
monkeypatch'leri test bitiminde geri alınır. Önceki testten focus, active, modal,
animasyon, modifier veya clipboard içeriği kalmaz.

## UI sürücüsü

`interaction/test_navigation.py`, varsayılan kapalı gezinme ayarını, klavye ve
kumanda eşlemelerini, analog eşiklerini/tekrarı, modal odak dönüşünü, otomatik
kaydırmayı ve metin düzenleme oturumlarını doğrular. Sürücüde `joystick_button`,
`joystick_axis`, `joystick_hat`, `controller_button`, `controller_axis` ve
`text_input` yardımcıları bulunur; son olayın tüketim sonucu `last_consumed`
üzerinden okunur. Cihaz açma/kapama testleri yalnızca SDL cihaz sınırını taklit
eder; gerçek widget routing'i çalışır. Fiziksel kumanda eşlemeleri bu headless
testlerin kapsamı dışındadır.

```python
import pygame

def test_example(root, driver):
    # root.add_child(widget) ile component'leri yerleştirin.
    driver.click((150, 100))
    driver.right_click((150, 100))
    driver.mouse_down((100, 100))
    driver.move_mouse((200, 100))
    driver.mouse_up((200, 100))
    driver.hover((200, 100))
    driver.drag((100, 100), (300, 100), steps=5, dt=0.016)
    driver.scroll(-3, pos=(150, 100))
    driver.scroll(1, pos=(150, 100), legacy=True)  # Button 4/5 protokolü
    driver.type_text("Hello World")
    driver.press_key(pygame.K_BACKSPACE)
    driver.key_down(pygame.K_LCTRL)
    driver.key_up(pygame.K_LCTRL)
    driver.press_key(pygame.K_a, mods=pygame.KMOD_CTRL)
    with driver.modifiers(pygame.KMOD_SHIFT | pygame.KMOD_ALT):
        driver.press_key(pygame.K_LEFT)
    driver.update(dt=0.016)  # Sadece kontrollü zaman ve UIManager.update
    driver.frame(dt=0.016)   # Update, arka plan temizliği ve root.draw
```

`click_widget(widget)` ve `hover_widget(widget)` **absolute** rectangle merkezini
kullanır. `widget_center(widget)` ayrıca import edilebilir. Sürücü merkezin
viewport içinde olup olmadığını kendisi düzeltmez: clipping ve koordinat
hatalarını görünür tutar. Layout kullanan testte ilk koordinat hesabından önce
`driver.frame(0)` çağırın; framework layout'u draw sırasında hesaplar.

`driver.dispatch(event)` ham `pygame.event.Event` gönderir ve event'teki konum,
mouse button ve modifier bilgilerini global input modeliyle senkronize eder.
`driver.pump_events()` testin `pygame.event.post()` ile bıraktığı event'leri işler.
Sürücünün normal etkileşimleri doğrudan dispatch edilir; `frame` queue'yu örtük
olarak tüketmez. Click, widget'ın `on_click()` metodunu doğrudan çağırmaz.

Pozitif wheel yukarı, negatif wheel aşağıdır. `press_key(..., mods=...)` geçici
modifier kullanır; Ctrl, Shift, Alt ve Meta için context manager da kullanılabilir.
`key_up` gerçek KEYUP üretir; UIManager hem KEYDOWN hem KEYUP iletir.
Her ikisinin focused component'a ulaşması regression testleriyle korunur.

`type_text`, mevcut TextInput API'sinin tükettiği `KEYDOWN.unicode` alanını
kullanır; newline/Tab için ilgili tuş event'lerini üretir. SDL `TEXTINPUT`/IME
destekleniyormuş gibi davranmaz. Shift, gönderilen unicode'u kendiliğinden
büyük harfe dönüştürmez; unicode metnini çağıran belirler.

Slider drag başlangıcında ve hareket sırasında frame gerektirir; mouse
koordinatlarını draw içinde okur. `drag` başlangıç, hareket ve release sonrası
frame'leri kendisi üretir. Ayrıntılı sıralama testlerinde düşük seviyeli
`mouse_down` / `move_mouse` / `frame` / `mouse_up` kullanın.

## Zaman ve clipboard

`clock.advance(dt)` yalnızca fake zamanı ilerletir. `driver.update/frame` hem
fake zamanı hem AnimationManager'ı aynı `dt` ile ilerletir. Fake clock,
TextInput'un `time.time()` referansını ve `pygame.time.get_ticks()` fonksiyonunu
besler; process-wide `time` modülü değiştirilmez. `sleep()` ve gerçek bekleme yoktur.
Çift tıklama sınanırken iki click arasında açıkça kontrollü zaman ilerletin.

`clipboard` fixture'ı `pygame.scrap.put/get` sınırında paylaşılan test belleği
kullanır. TextInput'un OS clipboard adaptörleri izole edilir; copy/cut/paste,
filtreleme, seçim ve undo implementasyonu gerçek haliyle çalışır:

```python
clipboard.put(pygame.SCRAP_TEXT, b"replacement")
driver.press_key(pygame.K_v, mods=pygame.KMOD_CTRL)
clipboard.get.assert_called_with(pygame.SCRAP_TEXT)
```

## Yeni widget için test yazma

Public getter/setter, default değerler, clamping ve callback argümanlarını unit
katmanına koyun. Etkileşimde press/release, dışarı release, right click,
disabled/invisible, child üstüne click ve tekrarları kapsayın. Focus/modal/layout
ile birleşen davranışlar için integration senaryosu ekleyin. Örneğin yeni bir
toggle widget'ında izlenecek desen mevcut ToggleButton üzerinden şöyledir:

```python
from unittest.mock import Mock
from pygame_widget_kit import ToggleButton

def test_toggle_click_changes_state_and_emits_once(root, driver):
    # Arrange
    toggle = ToggleButton(pos=(20, 20), state=False)
    callback = Mock()
    toggle.bind_on_toggle(callback, toggle)
    root.add_child(toggle)

    # Act
    driver.click_widget(toggle)
    driver.frame(0.2)

    # Assert
    assert toggle.get_state() is True
    assert toggle.knob_progress == 1
    callback.assert_called_once_with(toggle)
```

Ayrı bir testte `set_state(True, animated=False)` idempotence'ını, ikinci click'i,
disabled/invisible koşullarını ve başka widget'ın state'ini değiştiren callback'i
sınayın. Pozitif ve negatif örnekleri `pytest.mark.parametrize` ile paylaşın.
Beklenen sonucu framework implementasyonundan hesaplamayın; kullanıcıya görünen
sözleşmeyi açık yazın. API'de scroll getter bulunmadığında içerik koordinatı veya
scroll sonrasında tıklanan caret konumu gibi gözlemlenebilir sonucu kullanın.

## Yeni bug için regression testi

Önce bug'ı en küçük gerçek event dizisiyle yeniden üretin. Test adını belirli
davranışı anlatacak şekilde seçin; docstring'e varsa gerçek GitHub issue
bağlantısını yazın. [Teknik rapordaki](TECHNICAL_REPORT.md) `BUG-xx` kimlikleri
yerel kimliklerdir, GitHub issue numarası değildir.

```python
def test_hidden_button_during_press_does_not_fire(root, driver):
    # Örnek: Issue #NNN varsa gerçek URL'yi buraya ekleyin.
    from unittest.mock import Mock
    from pygame_widget_kit import Button
    button = Button(pos=(20, 20))
    callback = Mock()
    button.click_bind(callback)
    root.add_child(button)

    driver.mouse_down((100, 40))
    button.visible = False
    driver.mouse_up((100, 40))

    callback.assert_not_called()
```

Mevcut bug nedeniyle başarısız olan test kalır. `skip`, `xfail`, zayıflatılmış
assertion veya hata yutan CI adımı eklenmez. Production düzeltmesinden sonra
aynı test geçmelidir; güncel durum [sonuç raporunda](REPORT.md) kayıtlıdır.

## Coverage ve sıra bağımsızlığı

```bash
python -m pytest --cov=pygame_widget_kit --cov-report=term-missing --cov-report=xml --cov-report=json --cov-report=html --junitxml=test-results.xml
python -m pytest -p tests.helpers.order --test-order=reverse
python -m pytest -p tests.helpers.order --test-order=shuffle --test-seed=20261127
```

HTML: `htmlcov/index.html`; makine raporları: `coverage.xml`, `coverage.json`,
`test-results.xml`. Coverage branch ölçümü de açıktır; minimum eşik yoktur.
Coverage için production modülü/dosya veya legacy sınıf hariç tutulmaz. Özellikle
public olmayan eski `__TextInput` sınıfı da denominator'a dahildir; düşük dosya
oranını yorumlarken bunu hesaba katın. Hatalı testler coverage raporunun
üretilmesini engellemez; pytest başarısız exit code döndürmeye devam eder.

## Yayınlanan paket içeriği

Son kullanıcı yalnızca `python -m pip install pygame-widget-kit` çalıştırır;
pytest, pytest-cov ve build kurulmaz. Bu araçlar `requirements-test.txt` içinde
yalnız repository üzerinde çalışan geliştiriciler/CI içindir. `pyproject.toml`
herhangi bir test extra'sı sunmaz; pytest/coverage konfigürasyonu dependency
tanımlamaz ve yalnız geliştirici komutları tarafından okunur.

`[tool.setuptools.packages.find]` paket seçimini `src/pygame_widget_kit` ile
sınırlar, test paketlerini hariç tutar ve implicit namespace keşfini kapatır.
`include-package-data = false` ile paket dışı dosyaların veri olarak kurulması
engellenir. `MANIFEST.in`, kaynak arşivinden de `tests/`, `.github/`, geliştirme
script'leri, test requirements dosyası, demo entrypoint ve raporları çıkarır.
Kaynak arşivi için ayrıca manifest gereklidir; yalnız wheel paket keşfi kaynak
arşivinin varsayılan test seçimini kapatmaz.
[Setuptools dağıtım içeriği belgesi](https://setuptools.pypa.io/en/latest/userguide/miscellaneous.html)
bu ayrımı açıklar.

```bash
python -m build --outdir dist
python scripts/check_distribution.py dist
```

Kontrol script'i wheel ve sdist'i açıp test/geliştirme dosyası olmadığını, bütün
runtime Python modüllerinin yer aldığını ve metadata'da yalnız Pygame bağımlılığı
bulunduğunu doğrular. Test extra'sı bulunursa da hata verir. Her iki dağıtım
türü gereklidir; başarısız kontrol sıfırdan farklı exit code döndürür. Eski
artifact'leri karıştırmamak için sürüm doğrulamasında yeni bir output dizini
kullanabilirsiniz. Sdist'ten wheel üretimi de `python -m build` tarafından
gerçekleştirilir; testler sdist'te yokken paket yeniden build edilebilir.

## GitHub Actions ve main koruması

[Workflow](../.github/workflows/tests.yml), `main` hedefli pull request'lerde,
`main` push'larında ve `workflow_dispatch` ile çalışır. Ubuntu/Python 3.12
matrisi editable kurulum, ayrı geliştirme bağımlılıkları, wheel/sdist build ve
içerik kontrolü, bütün testler, branch coverage ve JUnit raporu üretir.
Raporlar test başarısız olsa da artifact olarak yüklenir. Test adımı başarısız
kalır; `continue-on-error` yoktur. Lokal macOS doğrulaması Ubuntu CI çalıştırması
anlamına gelmez; remote workflow bu görevde çalıştırılmadı.

Sabit required check: **`Widget functional tests (required)`**. Bu son job,
matrisin bütün sonuçlarını denetler ve failed/cancelled/skipped sonucu başarılı
saymaz. Yeni Python/OS eklemek için matris listelerini genişletin; bu required
job adını sabit tutun. Yeni hedefi önce gerçek ortamda doğrulayın.

Workflow dosyası tek başına merge engeli kurmaz. Repository yöneticisi ilk CI
çalıştırmasından sonra aşağıdaki ayarı yapmalıdır:

1. GitHub repository **Settings → Branches → Add branch protection rule**.
2. Branch name pattern: **`main`**.
3. **Require a pull request before merging** seçeneğini açın.
4. **Require status checks to pass before merging** seçeneğini açın ve
   **`Widget functional tests (required)`** check'ini GitHub Actions kaynağıyla seçin.
5. **Require branches to be up to date before merging** seçeneğini açın.
6. **Do not allow bypassing the above settings** seçeneğini açın; doğrudan push,
   force push veya yönetici bypass'ının test engelini aşmasına izin vermeyin.
7. Kaydedin; başarısız testli PR'ın merge edilemediğini doğrulayın.

Herhangi bir test veya paketleme kontrolü başarısızsa check kırmızı kalır.
Remote ayarlar değiştirilmedi. Hesabın planına ve yetkilerine göre branch protection veya
eşdeğer aktif Ruleset kullanılabilir. Merge queue kullanılırsa ayrıca
`merge_group` trigger'ı eklenmelidir; başlangıç workflow'u onu içermez.
[GitHub kurulum belgesi](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/managing-a-branch-protection-rule)
ve [required check açıklaması](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches)
ayrıntıları ve aynı job adının başka workflow'larda tekrar kullanılmaması
gerektiğini açıklar.
