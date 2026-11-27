/* Панель администратора — клиентские скрипты. Зависимостей нет. */
(function () {
  "use strict";

  document.querySelectorAll("[data-image-control]").forEach(function (control) {
    var picker = control.querySelector("[data-image-picker]");
    var file = picker.querySelector('input[type="file"]');
    var preview = control.querySelector("[data-image-preview]");
    var menu = control.querySelector("[data-image-menu]");
    var toggle = control.querySelector("[data-image-menu-toggle]");
    var replace = control.querySelector("[data-image-replace]");
    var removeField = control.querySelector("[data-image-remove-field]");
    var remove = removeField && removeField.querySelector("input");
    var undo = control.querySelector("[data-image-undo]");
    var status = control.querySelector("[data-image-status]");
    var crop = control.querySelector("[data-image-crop]");
    var cropToggle = control.querySelector("[data-image-crop-toggle]");
    var original = preview.getAttribute("src");
    var originalSet = preview.getAttribute("srcset");
    var reader = null;

    function closeCrop() {
      if (!crop) return;
      crop.hidden = true;
      cropToggle.setAttribute("aria-expanded", "false");
    }

    function refresh() {
      var removed = remove && remove.checked;
      var selected = file.files[0];
      control.classList.toggle("has-new-image", !!selected);
      if (reader && reader.readyState === FileReader.LOADING) reader.abort();
      if (selected || !originalSet) preview.removeAttribute("srcset");
      else preview.setAttribute("srcset", originalSet);
      if (!selected && original) preview.src = original;
      else preview.removeAttribute("src");
      preview.hidden = removed || !!selected || !original;
      if (selected && !removed) {
        reader = new FileReader();
        reader.onload = function () {
          preview.src = this.result;
          preview.hidden = false;
        };
        reader.readAsDataURL(selected);
      }
      status.textContent = removed ? "Будет удалено при сохранении" : "";
      undo.hidden = !removed && !selected;
      undo.setAttribute("aria-label", removed ? "Отменить удаление" : "Отменить выбор файла");
      if (menu) menu.hidden = removed;
      if (cropToggle) cropToggle.hidden = !!selected;
      if (removed || selected) closeCrop();
    }

    picker.classList.add("image-control__picker");
    replace.hidden = false;
    if (menu) menu.hidden = false;
    if (removeField) removeField.hidden = true;
    if (menu) menu.addEventListener("keydown", function (event) {
      if (event.key !== "Escape" || !menu.open) return;
      menu.open = false;
      toggle.focus();
    });
    closeCrop();
    replace.addEventListener("click", function () { file.click(); });
    file.addEventListener("change", function () {
      if (file.files.length && remove) remove.checked = false;
      if (menu && file.files.length) {
        menu.open = false;
        toggle.focus();
      }
      refresh();
    });
    if (remove) control.querySelector("[data-image-remove]").addEventListener("click", function () {
      file.value = "";
      file.dispatchEvent(new Event("change", { bubbles: true }));
      remove.checked = true;
      remove.dispatchEvent(new Event("change", { bubbles: true }));
      menu.open = false;
      refresh();
      undo.focus();
    });
    if (cropToggle) cropToggle.addEventListener("click", function () {
      crop.hidden = !crop.hidden;
      cropToggle.setAttribute("aria-expanded", String(!crop.hidden));
      if (!crop.hidden) crop.querySelector("[data-crop-rect]").focus();
    });
    undo.addEventListener("click", function () {
      if (remove) remove.checked = false;
      file.value = "";
      file.dispatchEvent(new Event("change", { bubbles: true }));
      (toggle || replace).focus();
    });
    refresh();
  });

  /* Всплывающее сообщение в углу экрана: не сдвигает страницу,
     в отличие от сообщения над таблицей */
  var toast = null;
  var toastTimer = null;

  function notify(text, isError) {
    if (!toast) {
      toast = document.createElement("div");
      toast.className = "toast";
      toast.setAttribute("role", "status");
      toast.setAttribute("aria-live", "polite");
      document.body.appendChild(toast);
    }
    toast.textContent = text;
    toast.classList.toggle("toast--error", !!isError);
    toast.classList.add("is-visible");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { toast.classList.remove("is-visible"); }, 3500);
  }

  /* Обработчики вместо атрибутов onsubmit/onchange/onclick в разметке: политика
     безопасности (CSP) запрещает встроенные скрипты, а эти работают из файла.
     data-confirm у формы — спросить перед отправкой; ловим на погружении,
     раньше обработчиков самих форм, чтобы отказ отменял и отправку через fetch. */
  document.addEventListener("submit", function (e) {
    var form = e.target;
    var question = form.getAttribute && form.getAttribute("data-confirm");
    if (question && !window.confirm(question)) {
      e.preventDefault();
      e.stopImmediatePropagation();
    }
  }, true);

  // data-autosubmit у списка фильтра — применить сразу при выборе
  document.addEventListener("change", function (e) {
    if (e.target.hasAttribute && e.target.hasAttribute("data-autosubmit") && e.target.form) {
      e.target.form.submit();
    }
  });

  /* Поле загрузки с data-max-mb: слишком большой файл или чужой тип отклоняем
     сразу при выборе, чтобы не ждать отправки десятков мегабайт ради отказа.
     Сервер проверяет то же самое — это только ускоряет ответ. */
  document.addEventListener("change", function (e) {
    var input = e.target;
    if (input.type !== "file" || !input.hasAttribute("data-max-mb")) return;
    var box = input.nextElementSibling;
    while (box && !box.hasAttribute("data-file-error")) box = box.nextElementSibling;
    var limits = JSON.parse(input.getAttribute("data-limits") || "{}");
    var totalMb = Number(input.getAttribute("data-total-mb"));
    var mb = 1024 * 1024;
    var problem = "";
    var total = 0;
    Array.prototype.forEach.call(input.files || [], function (file) {
      total += file.size;
      if (problem) return;
      var ext = (file.name.split(".").pop() || "").toLowerCase();
      if (!limits[ext]) {
        problem = "Недопустимый тип файла: «" + file.name + "».";
      } else if (file.size > limits[ext] * mb) {
        problem = "Размер файла «" + file.name + "» — " + (file.size / mb).toFixed(1) +
          " МБ, допустимо не более " + limits[ext] + " МБ.";
      }
    });
    if (!problem && total > totalMb * mb) {
      problem = "Общий размер файлов — " + (total / mb).toFixed(1) + " МБ, за одну загрузку допустимо не более " +
        totalMb + " МБ.";
    }
    if (problem) input.value = "";
    if (box) {
      box.textContent = problem;
      box.hidden = !problem;
    } else if (problem) {
      notify(problem, true);
    }
  }, true);

  // data-print — кнопка печати
  document.querySelectorAll("[data-print]").forEach(function (button) {
    button.addEventListener("click", function () { window.print(); });
  });

  /* Визуальный редактор текста (Jodit). Весит под мегабайт, поэтому грузится
     только на страницах, где есть поле с разметкой: textarea[data-rich].
     Адреса файлов приходят атрибутами тега этого скрипта.
     Без скрипта поле остаётся обычным, и HTML вводится вручную. */
  (function () {
    var self = document.currentScript;
    var fields = document.querySelectorAll("textarea[data-rich]");
    if (!fields.length || !self || !self.getAttribute("data-jodit-js")) return;
    // Загрузка идёт запросом вне формы, поэтому токен берётся из meta шаблона панели
    var meta = document.querySelector('meta[name="csrf-token"]');
    var csrfToken = meta ? meta.getAttribute("content") : "";
    var css = document.createElement("link");
    css.rel = "stylesheet";
    css.href = self.getAttribute("data-jodit-css");
    document.head.appendChild(css);
    var script = document.createElement("script");
    script.src = self.getAttribute("data-jodit-js");
    script.onload = function () {
      fields.forEach(function (field) {
        var editor = Jodit.make(field, {
          language: "ru",
          height: field.getAttribute("data-rich") === "small" ? 220 : 420,
          toolbarAdaptive: false,
          buttons: "paragraph,bold,italic,underline,strikethrough,|,ul,ol,|,align,|,link,image,table,|," +
                   "hr,eraser,|,undo,redo,|,source,fullsize",
          controls: {
            paragraph: { list: { p: "Обычный текст", h2: "Заголовок", h3: "Подзаголовок",
                                 h4: "Малый заголовок", blockquote: "Цитата" } }
          },
          // Текст из Word вставляется без его шрифтов, цветов и пустых стилей
          askBeforePasteHTML: false,
          askBeforePasteFromWord: false,
          defaultActionOnPaste: "insert_clear_html",
          // Файл картинки грузится на сервер (/admin/upload), в текст попадает ссылка на
          // /static/uploads: base64 раздул бы и страницу, и базу. Токен — в заголовке,
          // потому что запрос идёт мимо формы. При HTTP-ошибке Jodit тело ответа не
          // читает, поэтому текст подсказки задаём здесь.
          uploader: {
            url: self.getAttribute("data-upload-url") || "",
            insertImageAsBase64URI: false,
            headers: { "X-CSRFToken": csrfToken },
            getMessage: function (response) {
              var messages = response && response.data && response.data.messages;
              return (messages && messages.join(" ")) ||
                "Не удалось загрузить картинку: проверьте её тип и размер.";
            }
          },
          showCharsCounter: false, showWordsCounter: false, showXPathInStatusbar: false
        });
        // Форма следит за правками (ниже): редактор сообщает о каждой,
        // а текст, каким он стал после загрузки редактора, считается исходным
        field.jodit = editor;
        editor.e.on("change", function () {
          field.dispatchEvent(new Event("change", { bubbles: true }));
        });
        var rebase = function () {
          field.dispatchEvent(new CustomEvent("admin:rebase", { bubbles: true }));
        };
        rebase();
        if (editor.waitForReady) editor.waitForReady().then(rebase);
      });
    };
    document.body.appendChild(script);
  })();

  /* Переключатель «опубликовано / скрыто» в таблицах: меняется на месте,
     без перезагрузки и прокрутки. Без скрипта форма отправляется как обычно. */
  document.querySelectorAll("form[data-publish-toggle]").forEach(function (form) {
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var button = form.querySelector("button");
      if (button.disabled) return;
      button.disabled = true;
      fetch(form.action, {
        method: "POST",
        body: new FormData(form),
        headers: { "X-Requested-With": "fetch" },
        credentials: "same-origin"
      })
        .then(function (r) {
          if (!r.ok) throw new Error(r.status);
          return r.json();
        })
        .then(function (data) {
          var on = data.published;
          button.textContent = button.getAttribute(on ? "data-on" : "data-off");
          button.classList.toggle("badge--on", on);
          button.classList.toggle("badge--off", !on);
          button.setAttribute("aria-pressed", on ? "true" : "false");
          button.title = on ? "Скрыть с сайта" : "Показать на сайте";
          notify(data.message);
        })
        .catch(function () {
          notify("Не удалось изменить статус. Обновите страницу и повторите попытку.", true);
        })
        .then(function () { button.disabled = false; });
    });
  });

  /* Перестановка фото и видео в галерее: миниатюра переезжает на месте,
     без перезагрузки и прокрутки. Без скрипта форма отправляется как обычно. */
  function syncThumbs(grid) {
    var thumbs = grid.querySelectorAll(".thumb");
    thumbs.forEach(function (thumb, i) {
      var num = thumb.querySelector(".thumb__num");
      if (num) num.textContent = (i + 1) + ".";
      var up = thumb.querySelector('[data-dir="up"]');
      var down = thumb.querySelector('[data-dir="down"]');
      if (up) up.disabled = i === 0;
      if (down) down.disabled = i === thumbs.length - 1;
    });
  }

  document.querySelectorAll("form[data-media-move]").forEach(function (form) {
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      // Какая стрелка нажата: FormData кнопку-отправителя сама не добавляет
      var button = e.submitter || document.activeElement;
      var dir = button && button.getAttribute("data-dir");
      if (!dir) return;
      var thumb = form.closest(".thumb");
      var grid = thumb.parentNode;
      var body = new FormData(form);
      body.set("dir", dir);
      form.querySelectorAll("button").forEach(function (b) { b.disabled = true; });

      fetch(form.action, {
        method: "POST",
        body: body,
        headers: { "X-Requested-With": "fetch" },
        credentials: "same-origin"
      })
        .then(function (r) {
          if (!r.ok) throw new Error(r.status);
          return r.json();
        })
        .then(function (data) {
          if (data.moved) {
            if (dir === "up" && thumb.previousElementSibling) {
              grid.insertBefore(thumb, thumb.previousElementSibling);
            } else if (dir === "down" && thumb.nextElementSibling) {
              grid.insertBefore(thumb.nextElementSibling, thumb);
            }
          }
          // Фокус остаётся на той же стрелке: можно двигать фото клавиатурой подряд
          var again = thumb.querySelector('[data-dir="' + dir + '"]');
          syncThumbs(grid);
          if (again && !again.disabled) again.focus();
        })
        .catch(function () {
          syncThumbs(grid);
          notify("Не удалось изменить порядок. Обновите страницу и повторите попытку.", true);
        });
    });
  });

  /* Форма записи (событие, новость, коллектив, страница): кнопка «Сохранить»
     нажимается, только когда в форме что-то поменяли, а уход со страницы
     с несохранёнными правками браузер переспрашивает. Визуальный редактор
     подключается позже и присылает событие admin:rebase — после него текст
     в редакторе считается исходным. */
  function fieldValue(el) {
    if (el.type === "checkbox" || el.type === "radio") return el.checked ? "1" : "";
    if (el.type === "file") {
      return Array.prototype.map.call(el.files || [], function (f) { return f.name; }).join("|");
    }
    if (el.jodit) return el.jodit.value;
    if (el.multiple) {
      return Array.prototype.filter.call(el.options, function (o) { return o.selected; })
        .map(function (o) { return o.value; }).join("|");
    }
    return el.value;
  }

  document.querySelectorAll("form[data-track-changes]").forEach(function (form) {
    var forced = form.hasAttribute("data-unsaved");  // форма вернулась с ошибкой: ничего ещё не сохранено
    // Кнопки стоят в панели внизу страницы, вне формы, и связаны с ней атрибутом form
    var bar = (form.id && document.querySelector('[data-actions-for="' + form.id + '"]')) || form;
    var note = bar.querySelector("[data-dirty-note]");
    var base = new Map();
    var dirty = false;
    var submitting = false;

    // Только поля, которые были в форме при загрузке: визуальный редактор
    // добавляет свои служебные поля, и они не правки редактора сайта.
    // Скрытые поля обычно не считаются правкой, но поля кадра (x/y/w/h/ratio)
    // скрыты и при этом меняются перетаскиванием рамки — они помечены data-track.
    var fields = Array.prototype.filter.call(form.elements, function (el) {
      return el.name && el.tagName !== "BUTTON" && (el.type !== "hidden" || el.hasAttribute("data-track"));
    });
    fields.forEach(function (el) { base.set(el, fieldValue(el)); });

    function update() {
      dirty = forced || fields.some(function (el) { return base.get(el) !== fieldValue(el); });
      bar.querySelectorAll("[data-needs-change]").forEach(function (b) { b.disabled = !dirty; });
      bar.querySelectorAll("[data-clean-href]").forEach(function (b) {
        var label = b.getAttribute(dirty ? "data-dirty-label" : "data-clean-label");
        if (label) b.textContent = label;
      });
      if (note) note.hidden = !dirty;
    }

    form.addEventListener("input", update);
    form.addEventListener("change", update);
    form.addEventListener("admin:rebase", function (e) {
      if (!base.has(e.target)) return;
      base.set(e.target, fieldValue(e.target));
      update();
    });

    bar.addEventListener("click", function (e) {
      var button = e.target.closest("button[type=submit]");
      if (!button) return;
      // Ничего не меняли — «Посмотреть» просто открывает страницу, без сохранения
      var href = button.getAttribute("data-clean-href");
      if (href && !dirty) {
        e.preventDefault();
        window.location.href = href;
        return;
      }
      var question = button.getAttribute("data-confirm");
      if (question && !window.confirm(question)) e.preventDefault();
    });

    form.addEventListener("submit", function () { submitting = true; });
    window.addEventListener("beforeunload", function (e) {
      if (dirty && !submitting) {
        e.preventDefault();
        e.returnValue = "";
      }
    });

    // Ctrl+S — сохранить, как в обычных программах
    document.addEventListener("keydown", function (e) {
      if ((e.ctrlKey || e.metaKey) && (e.key === "s" || e.key === "ы")) {
        e.preventDefault();
        var save = bar.querySelector("[data-save-default]");
        if (save && !save.disabled) form.requestSubmit ? form.requestSubmit(save) : save.click();
      }
    });

    update();
  });

  /* Галочки «Коллективы в программе»: снять все разом */
  document.querySelectorAll("[data-picks]").forEach(function (box) {
    var clear = box.querySelector("[data-picks-clear]");
    if (!clear) return;
    clear.addEventListener("click", function () {
      box.querySelectorAll("input[type=checkbox]").forEach(function (c) { c.checked = false; });
      box.dispatchEvent(new Event("change", { bubbles: true }));
    });
  });

  /* Статус концерта: поле «Прежняя дата» нужно только перенесённому концерту */
  document.querySelectorAll("select[data-status-select]").forEach(function (select) {
    var field = document.querySelector("[data-previous-date]");
    if (!field) return;
    select.addEventListener("change", function () { field.hidden = select.value !== "rescheduled"; });
  });

  /* Адрес страницы. У новой записи он идёт за названием, пока редактор
     не поправил его сам; стёр поле — адрес снова идёт за названием.
     Свободен ли адрес, спрашиваем у сервера: занятый получает хвост «-2». */
  document.querySelectorAll("input[data-slug]").forEach(function (input) {
    var source = document.querySelector(input.getAttribute("data-slug-source"));
    var field = input.closest(".field");
    var hint = field.querySelector("[data-slug-hint]");
    var reset = field.querySelector("[data-slug-reset]");
    var defaultHint = hint.textContent;
    var resetLabel = reset && reset.textContent;
    var feedbackTimer;
    function clearFeedback() {
      clearTimeout(feedbackTimer);
      if (reset) {
        reset.textContent = resetLabel;
        reset.classList.remove("slug-reset--done");
      }
    }
    var auto = !input.value;
    var timer = null;
    var seq = 0;

    function say(text, suggestion) {
      hint.textContent = text;
      hint.classList.toggle("hint--warn", !!suggestion);
      if (suggestion) {
        var use = document.createElement("button");
        use.type = "button";
        use.className = "link-btn";
        use.textContent = "Использовать «" + suggestion + "»";
        use.addEventListener("click", function () {
          clearFeedback();
          setSlug(suggestion);
          input.focus();
          say("✓ Адрес подставлен");
          feedbackTimer = setTimeout(function () { say(defaultHint); }, 1200);
        });
        hint.appendChild(document.createTextNode(" "));
        hint.appendChild(use);
      }
    }

    function setSlug(value) {
      input.value = value;
      // change, а не input: input означал бы, что адрес правили руками
      input.dispatchEvent(new Event("change", { bubbles: true }));
    }

    function check(fromButton) {
      var mine = ++seq;
      var params = new URLSearchParams({
        kind: input.getAttribute("data-slug-kind"),
        id: input.getAttribute("data-slug-id"),
        title: source ? source.value : "",
        slug: auto ? "" : input.value
      });
      fetch(input.getAttribute("data-slug-url") + "?" + params, { credentials: "same-origin" })
        .then(function (r) {
          if (!r.ok) throw new Error(r.status);
          return r.json();
        })
        .then(function (data) {
          if (mine !== seq) return;  // пока ждали ответ, текст уже поменяли
          if (auto) {
            setSlug(data.slug);
            say(data.taken
              ? "Адрес «" + data.wanted + "» уже используется другой записью, поэтому назначен адрес «" + data.slug + "»."
              : defaultHint);
            if (fromButton && data.slug) {
              reset.textContent = "✓ Адрес сформирован";
              reset.classList.add("slug-reset--done");
              feedbackTimer = setTimeout(clearFeedback, 1200);
            }
          } else if (!input.value) {
            say(defaultHint);
          } else if (data.taken) {
            say("Адрес «" + data.wanted + "» уже используется другой записью.", data.slug);
          } else if (data.slug !== input.value) {
            say("Адрес будет сохранён в виде «" + data.slug + "».", data.slug);
          } else {
            say(defaultHint);
          }
        })
        .catch(function () {
          if (fromButton && mine === seq) say("Не удалось сформировать адрес. Попробуйте ещё раз.");
        });
    }

    function later() {
      ++seq;
      clearFeedback();
      say(defaultHint);
      clearTimeout(timer);
      timer = setTimeout(check, 300);
    }

    if (source) {
      source.addEventListener("input", function () { if (auto) later(); });
    }
    input.addEventListener("input", function () {
      auto = !input.value.trim();
      later();
    });
    if (reset) {
      reset.addEventListener("click", function () {
        clearTimeout(timer);
        clearFeedback();
        say(defaultHint);
        auto = true;
        check(true);
      });
    }
  });

  /* Точка фокуса картинки (макрос admin/_focal.html): клик по превью ставит
     маркер и записывает доли ширины и высоты в скрытые поля формы.
     Обработчик один на документ — пикеров на странице может быть несколько,
     а встроенные скрипты запрещает CSP. */
  document.addEventListener("click", function (e) {
    var box = e.target.closest && e.target.closest("[data-focal-box]");
    if (!box) return;
    var wrap = box.closest("[data-focal]");
    var rect = box.getBoundingClientRect();
    if (!wrap || !rect.width || !rect.height) return;
    var fx = Math.min(1, Math.max(0, (e.clientX - rect.left) / rect.width));
    var fy = Math.min(1, Math.max(0, (e.clientY - rect.top) / rect.height));
    Array.prototype.forEach.call(wrap.querySelectorAll("input[type=hidden]"), function (input, i) {
      input.value = (i ? fy : fx).toFixed(3);
    });
    var mark = box.querySelector("[data-focal-mark]");
    if (mark) {
      mark.style.left = (fx * 100).toFixed(1) + "%";
      mark.style.top = (fy * 100).toFixed(1) + "%";
    }
  });

  /* Прямоугольный кадр картинки (макрос admin/_crop.html): перетаскивание рамки,
     resize за ручки, пресеты соотношения. Обработчик один на документ — пикеров
     на странице может быть несколько, а встроенные скрипты запрещает CSP. */
  var cropState = null;
  
  function updateCropUI(crop, x, y, w, h) {
    // Clamp в [0..1], min w/h ≥ 0.05
    w = Math.max(0.05, Math.min(1 - x, w));
    h = Math.max(0.05, Math.min(1 - y, h));
    x = Math.max(0, Math.min(1 - w, x));
    y = Math.max(0, Math.min(1 - h, y));
    
    var rect = crop.querySelector("[data-crop-rect]");
    if (rect) {
      rect.style.left = (x * 100) + "%";
      rect.style.top = (y * 100) + "%";
      rect.style.width = (w * 100) + "%";
      rect.style.height = (h * 100) + "%";
    }
    
    // Обновляем hidden inputs
    var fx = crop.querySelector('[data-crop-field="x"]');
    var fy = crop.querySelector('[data-crop-field="y"]');
    var fw = crop.querySelector('[data-crop-field="w"]');
    var fh = crop.querySelector('[data-crop-field="h"]');
    if (fx) { fx.value = x.toFixed(4); fx.dispatchEvent(new Event("input", { bubbles: true })); }
    if (fy) { fy.value = y.toFixed(4); fy.dispatchEvent(new Event("input", { bubbles: true })); }
    if (fw) { fw.value = w.toFixed(4); fw.dispatchEvent(new Event("input", { bubbles: true })); }
    if (fh) { fh.value = h.toFixed(4); fh.dispatchEvent(new Event("input", { bubbles: true })); }

    // Подпись с долями
    var caption = crop.querySelector("[data-crop-caption]");
    if (caption) {
      var ratioInput = crop.querySelector('[data-crop-field="ratio"]');
      var activePreset = crop.querySelector(".crop__preset.is-active[data-crop-ratio]");
      var presetKey = activePreset ? activePreset.getAttribute("data-crop-ratio") : "";
      var rText;
      if (ratioInput && ratioInput.value) {
        rText = ", пропорция " + ratioInput.value;       // фиксированный пресет 16:9 и т.п.
      } else if (w < 0.999 || h < 0.999) {
        rText = ", свободно";                            // рамка задана, но без фиксированной пропорции
      } else {
        rText = "";
      }
      if (w >= 0.999 && h >= 0.999) {
        caption.textContent = "Кадр не задан: на сайте используется всё фото целиком.";
      } else {
        caption.textContent = "Кадр — " + Math.round(w * 100) + "% ширины и " + Math.round(h * 100) + "% высоты фото" + rText + ".";
      }
    }
  }

  // Пользователь потянул рамку от исходной формы — фиксированная пропорция больше
  // не держится, поэтому переключаем подсветку на «Свободно» и обнуляем пресет.
  // Скрытое поле ratio при этом очищается: серверный whitelist CROP_RATIOS не принимает
  // служебные метки «free»/«full», а без рамки-пресета кадр остаётся свободным.
  function switchCropToFree(crop) {
    var ratioInput = crop.querySelector('[data-crop-field="ratio"]');
    if (ratioInput && ratioInput.value) {
      ratioInput.value = "";
      ratioInput.dispatchEvent(new Event("input", { bubbles: true }));
    }
    Array.prototype.forEach.call(crop.querySelectorAll("[data-crop-ratio]"), function (b) {
      var free = b.getAttribute("data-crop-ratio") === "free";
      b.classList.toggle("is-active", free);
      b.setAttribute("aria-pressed", free ? "true" : "false");
    });
  }
  
  document.addEventListener("pointerdown", function (e) {
    var handle = e.target.closest && e.target.closest("[data-crop-handle]");
    var rect = e.target.closest && e.target.closest("[data-crop-rect]");
    if (!handle && !rect) return;
    
    var crop = (handle || rect).closest("[data-crop]");
    var box = crop && crop.querySelector("[data-crop-box]");
    if (!crop || !box) return;
    
    var bRect = box.getBoundingClientRect();
    if (!bRect.width || !bRect.height) return;
    
    var currentX = parseFloat(crop.querySelector('[data-crop-field="x"]').value) || 0;
    var currentY = parseFloat(crop.querySelector('[data-crop-field="y"]').value) || 0;
    var currentW = parseFloat(crop.querySelector('[data-crop-field="w"]').value) || 1;
    var currentH = parseFloat(crop.querySelector('[data-crop-field="h"]').value) || 1;
    
    cropState = {
      crop: crop,
      box: box,
      mode: handle ? handle.getAttribute("data-crop-handle") : "move",
      startX: e.clientX,
      startY: e.clientY,
      origX: currentX,
      origY: currentY,
      origW: currentW,
      origH: currentH
    };
    
    if (handle) {
      e.preventDefault();
      try { handle.setPointerCapture(e.pointerId); } catch (err) {}
    }
  });
  
  document.addEventListener("pointermove", function (e) {
    if (!cropState) return;
    
    var dx = (e.clientX - cropState.startX) / cropState.box.offsetWidth;
    var dy = (e.clientY - cropState.startY) / cropState.box.offsetHeight;
    var nx = cropState.origX, ny = cropState.origY, nw = cropState.origW, nh = cropState.origH;
    
    switch (cropState.mode) {
      case "move":
        nx += dx;
        ny += dy;
        break;
      case "nw":
        nx += dx; ny += dy; nw -= dx; nh -= dy;
        break;
      case "n":
        ny += dy; nh -= dy;
        break;
      case "ne":
        ny += dy; nw += dx; nh -= dy;
        break;
      case "e":
        nw += dx;
        break;
      case "se":
        nw += dx; nh += dy;
        break;
      case "s":
        nh += dy;
        break;
      case "sw":
        nx += dx; nw -= dx; nh += dy;
        break;
      case "w":
        nx += dx; nw -= dx;
        break;
    }
    
    // Любое движение ручки меняет форму рамки — фиксируем это как «Свободно»
    // (move только перемещает, пропорцию не ломает — пресет оставляем).
    if (cropState.mode !== "move") {
      switchCropToFree(cropState.crop);
    }
    updateCropUI(cropState.crop, nx, ny, nw, nh);
  });
  
  document.addEventListener("pointerup", function () {
    cropState = null;
  });
  
  // Кнопки пресетов
  document.addEventListener("click", function (e) {
    var btn = e.target.closest && e.target.closest("[data-crop-ratio]");
    if (!btn) return;
    
    var crop = btn.closest("[data-crop]");
    if (!crop) return;
    
    var ratioKey = btn.getAttribute("data-crop-ratio");
    var ratioInput = crop.querySelector('[data-crop-field="ratio"]');
    if (ratioInput) {
      ratioInput.value = ratioKey === "free" || ratioKey === "full" ? "" : ratioKey;
      ratioInput.dispatchEvent(new Event("input", { bubbles: true }));
    }
    
    Array.prototype.forEach.call(crop.querySelectorAll("[data-crop-ratio]"), function (b) {
      b.classList.toggle("is-active", b === btn);
      b.setAttribute("aria-pressed", b === btn ? "true" : "false");
    });
    
    var x = parseFloat(crop.querySelector('[data-crop-field="x"]').value) || 0;
    var y = parseFloat(crop.querySelector('[data-crop-field="y"]').value) || 0;
    var w = parseFloat(crop.querySelector('[data-crop-field="w"]').value) || 1;
    var h = parseFloat(crop.querySelector('[data-crop-field="h"]').value) || 1;
    
    if (ratioKey === "full") {
      updateCropUI(crop, 0, 0, 1, 1);
    } else if (ratioKey !== "free") {
      var parts = ratioKey.split(":");
      var ar = parseInt(parts[0]) / parseInt(parts[1]);
      // Вписываем рамку с нужным aspect ratio в текущую область или весь кадр
      var maxW = 1, maxH = 1;
      var newW = ar <= maxW / maxH ? ar * maxH : maxW;
      var newH = ar <= maxW / maxH ? maxH : maxW / ar;
      var cx = x + w / 2, cy = y + h / 2;
      updateCropUI(crop, Math.max(0, cx - newW / 2), Math.max(0, cy - newH / 2), newW, newH);
    }
  });

  /* Показ/скрытие inline-пикера кадра в галерее (кнопка «Задать кадр») */
  document.addEventListener("click", function (e) {
    var toggle = e.target.closest && e.target.closest("[data-crop-toggle]");
    if (!toggle) return;
    
    var thumbBody = toggle.closest(".thumb__body");
    var cropForm = thumbBody && thumbBody.querySelector("[data-crop-form]");
    if (!cropForm) return;
    
    var isVisible = cropForm.style.display !== "none";
    cropForm.style.display = isVisible ? "none" : "block";
    toggle.textContent = isVisible ? "Задать кадр" : "Скрыть";
  });
})();

