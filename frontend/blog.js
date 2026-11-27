import { createApp, ref, watch, onMounted, onUnmounted } from "vue/dist/vue.esm-bundler.js";

const formatDate = (value) => new Date(value).toLocaleDateString("ru-RU", {
  day: "numeric", month: "long", year: "numeric", timeZone: "UTC"
});

const listRoot = document.getElementById("vue-blog-list");
if (listRoot) {
  const apiUrl = listRoot.dataset.apiUrl;
  createApp({
    setup() {
      const params = new URLSearchParams(location.search);
      const query = ref(params.get("q") || "");
      const year = ref(params.get("year") || "");
      const page = ref(Math.max(1, Number.parseInt(params.get("page"), 10) || 1));
      const posts = ref([]);
      const years = ref([]);
      const totalPages = ref(1);
      const loading = ref(true);
      const error = ref("");
      let timer;
      let controller;

      async function load() {
        clearTimeout(timer);
        controller?.abort();
        controller = new AbortController();
        const current = controller;
        loading.value = true;
        error.value = "";
        const search = new URLSearchParams();
        if (query.value.trim()) search.set("q", query.value.trim());
        if (year.value) search.set("year", year.value);
        if (page.value > 1) search.set("page", page.value);
        history.replaceState(null, "", location.pathname + (search.size ? `?${search}` : "") + location.hash);
        try {
          const response = await fetch(`${apiUrl}?${search}`, { signal: current.signal });
          if (!response.ok) throw new Error("Не удалось загрузить записи. Попробуйте ещё раз.");
          const data = await response.json();
          posts.value = data.results;
          years.value = data.years;
          totalPages.value = data.total_pages;
          page.value = data.page;
        } catch (err) {
          if (err.name !== "AbortError") error.value = err.message;
        } finally {
          if (controller === current && !current.signal.aborted) loading.value = false;
        }
      }
      function filterChanged() {
        page.value = 1;
        clearTimeout(timer);
        controller?.abort();
        loading.value = true;
        timer = setTimeout(load, 300);
      }
      function reset() { query.value = ""; year.value = ""; }
      function changePage(number) { page.value = number; load(); }
      watch([query, year], filterChanged);
      onMounted(load);
      onUnmounted(() => { clearTimeout(timer); controller?.abort(); });
      return { query, year, page, posts, years, totalPages, loading, error, load, reset, changePage, formatDate, blogUrl: listRoot.dataset.blogUrl };
    },
    template: `
      <div>
        <form class="row g-3 align-items-end mb-4" role="search" @submit.prevent="load">
          <div class="col-sm-6 col-lg-5">
            <label for="vue-search" class="form-label">Поиск по записям</label>
            <input id="vue-search" class="form-control" type="search" v-model="query" placeholder="Название или текст">
          </div>
          <div class="col-sm-3 col-lg-2">
            <label for="vue-year" class="form-label">Год</label>
            <select id="vue-year" class="form-select" v-model="year">
              <option value="">Все годы</option>
              <option v-for="item in years" :key="item" :value="String(item)">{{ item }}</option>
            </select>
          </div>
          <div class="col-auto">
            <button class="btn btn-accent" type="submit">Найти</button>
            <button v-if="query || year" class="btn btn-link project-link" type="button" @click="reset">Сбросить</button>
          </div>
        </form>
        <p v-if="loading" role="status">Загрузка записей…</p>
        <div v-else-if="error" class="alert alert-danger" role="alert">{{ error }} <button class="btn btn-link" @click="load">Повторить</button></div>
        <template v-else>
          <div class="blog-list d-grid gap-3">
            <article v-for="post in posts" :key="post.slug" class="blog-post">
              <time class="eyebrow d-block mb-2" :datetime="post.published_at">{{ formatDate(post.published_at) }}</time>
              <h2><a class="project-link" :href="blogUrl + encodeURIComponent(post.slug) + '/'">{{ post.title }}</a></h2>
              <p>{{ post.excerpt }}</p><p class="small mt-3">Комментарии: {{ post.comments_count }}</p>
            </article>
            <p v-if="!posts.length">{{ query || year ? 'По заданным условиям записей не найдено.' : 'Здесь скоро появятся записи.' }}</p>
          </div>
          <nav v-if="totalPages > 1" class="mt-4" aria-label="Страницы блога">
            <ul class="pagination flex-wrap">
              <li v-if="page > 1" class="page-item"><button class="page-link" @click="changePage(page - 1)">Назад</button></li>
              <li v-for="number in totalPages" :key="number" class="page-item" :class="{ active: number === page }">
                <button class="page-link" :aria-current="number === page ? 'page' : null" @click="changePage(number)">{{ number }}</button>
              </li>
              <li v-if="page < totalPages" class="page-item"><button class="page-link" @click="changePage(page + 1)">Вперёд</button></li>
            </ul>
          </nav>
        </template>
      </div>`
  }).mount(listRoot);
}

const detailRoot = document.getElementById("vue-blog-detail");
if (detailRoot) {
  createApp({
    setup() {
      const post = ref(null);
      const name = ref("");
      const text = ref("");
      const errors = ref({});
      const notice = ref("");
      const error = ref("");
      const loading = ref(true);
      const sending = ref(false);
      async function load() {
        loading.value = true;
        error.value = "";
        try {
          const response = await fetch(detailRoot.dataset.apiUrl);
          if (!response.ok) throw new Error("Не удалось загрузить статью.");
          post.value = await response.json();
        } catch (err) { error.value = err.message; }
        finally { loading.value = false; }
      }
      async function submit() {
        sending.value = true;
        errors.value = {};
        notice.value = "";
        error.value = "";
        const token = document.querySelector("#vue-csrf input[name=csrfmiddlewaretoken]")?.value;
        try {
          const response = await fetch(detailRoot.dataset.commentUrl, {
            method: "POST",
            headers: { "Content-Type": "application/json", "X-CSRFToken": token || "" },
            body: JSON.stringify({ name: name.value, text: text.value })
          });
          if (response.status === 400) {
            errors.value = (await response.json()).errors;
          } else if (!response.ok) {
            throw new Error("Не удалось отправить комментарий. Обновите страницу и попробуйте ещё раз.");
          } else {
            const data = await response.json();
            notice.value = data.message;
            name.value = "";
            text.value = "";
            if (data.status === "published") {
              post.value.comments.push(data.comment);
              post.value.comments_count += 1;
            }
          }
        } catch (err) { error.value = err.message; }
        finally { sending.value = false; }
      }
      onMounted(load);
      return { post, name, text, errors, notice, error, loading, sending, submit, load, formatDate, blogUrl: detailRoot.dataset.blogUrl };
    },
    template: `
      <div>
        <p v-if="loading" role="status">Загрузка статьи…</p>
        <div v-else-if="!post" class="alert alert-danger" role="alert">{{ error }} <button class="btn btn-link" @click="load">Повторить</button></div>
        <template v-else>
          <article>
            <header class="page-heading">
              <p class="eyebrow"><a class="project-link" :href="blogUrl">← Все записи</a></p>
              <h1>{{ post.title }}</h1>
              <time class="eyebrow d-block mt-3" :datetime="post.published_at">{{ formatDate(post.published_at) }}</time>
            </header>
            <div class="blog-list"><div class="blog-post" v-html="post.body"></div></div>
          </article>
          <section id="comments" class="blog-list mt-5" aria-labelledby="vue-comments-title">
            <h2 id="vue-comments-title" class="h3 fw-bold mb-3">Комментарии: {{ post.comments_count }}</h2>
            <p v-if="notice" class="alert alert-info" role="status">{{ notice }}</p>
            <p v-if="error" class="alert alert-danger" role="alert">{{ error }}</p>
            <div class="d-grid gap-3 mb-4">
              <article v-for="(comment, index) in post.comments" :key="index" class="blog-post">
                <p class="mb-2"><strong>{{ comment.name }}</strong> · <time :datetime="comment.created_at">{{ formatDate(comment.created_at) }}</time></p>
                <p style="white-space: pre-line">{{ comment.text }}</p>
              </article>
              <p v-if="!post.comments.length">Пока нет комментариев. Напишите первый!</p>
            </div>
            <form class="blog-post" @submit.prevent="submit">
              <h3 class="h5">Оставить комментарий</h3>
              <div class="mb-3"><label for="vue-name" class="form-label">Имя</label>
                <input id="vue-name" class="form-control" v-model="name" maxlength="100" required>
                <ul v-if="errors.name" class="errorlist"><li v-for="item in errors.name" :key="item">{{ item }}</li></ul>
              </div>
              <div class="mb-3"><label for="vue-text" class="form-label">Комментарий</label>
                <textarea id="vue-text" class="form-control" v-model="text" rows="4" maxlength="2000" required></textarea>
                <ul v-if="errors.text" class="errorlist"><li v-for="item in errors.text" :key="item">{{ item }}</li></ul>
              </div>
              <button class="btn btn-accent" :disabled="sending">{{ sending ? 'Отправка…' : 'Отправить' }}</button>
            </form>
          </section>
        </template>
      </div>`
  }).mount(detailRoot);
}
