const { createApp, ref, computed, onMounted } = Vue;

const NAV = [
  { id: "dashboard", title: "总览" },
  { id: "councils", title: "议事会" },
  { id: "power", title: "委托算力" },
  { id: "snapshots", title: "投票快照" },
  { id: "proposals", title: "提案" },
  { id: "ballots", title: "投票" },
  { id: "timelock", title: "时锁队列" },
  { id: "execute", title: "执行回执" },
  { id: "veto", title: "监护否决" },
  { id: "history", title: "时间线" },
  { id: "quorum", title: "法定人数" },
  { id: "reports", title: "治理报表" },
  { id: "stubs", title: "空桩" },
];

createApp({
  components: {
    dashboard: VSDashboard,
    councils: VSCouncils,
    power: VSPower,
    snapshots: VSSnapshots,
    proposals: VSProposals,
    ballots: VSBallots,
    timelock: VSTimelock,
    execute: VSExecute,
    veto: VSVeto,
    history: VSHistory,
    quorum: VSQuorum,
    reports: VSReports,
    stubs: VSStubs,
  },
  setup() {
    const user = ref(null);
    const page = ref("dashboard");
    const refreshKey = ref(0);
    const loginForm = ref({ username: "admin", password: "admin123" });
    const err = ref("");
    const title = computed(() => (NAV.find((x) => x.id === page.value) || {}).title || "");

    async function tryMe() {
      if (!VSApi.getToken()) return;
      try { user.value = await VSApi.me(); err.value = ""; }
      catch (e) { VSApi.setToken(""); user.value = null; }
    }

    async function doLogin() {
      try {
        const res = await VSApi.login(loginForm.value.username, loginForm.value.password);
        VSApi.setToken(res.token);
        user.value = res;
        err.value = "";
        page.value = "dashboard";
        refreshKey.value++;
      } catch (e) { err.value = e.message; }
    }

    async function doLogout() {
      try { await VSApi.logout(); } catch (e) {}
      VSApi.setToken("");
      user.value = null;
    }

    function go(id) {
      page.value = id;
      refreshKey.value++;
    }

    onMounted(tryMe);

    return { user, page, refreshKey, loginForm, err, title, nav: NAV, doLogin, doLogout, go };
  },
  template: `
  <div v-if="!user" class="login-shell">
    <div class="login-card">
      <h1 class="brand-mark">议决时锁台</h1>
      <p class="brand-sub">voteseal · 链上治理议决与时锁执行</p>
      <div class="msg err" v-if="err">{{ err }}</div>
      <div class="field"><label>用户</label><input v-model="loginForm.username" /></div>
      <div class="field"><label>密码</label><input type="password" v-model="loginForm.password" /></div>
      <button class="btn" @click="doLogin">进入议事厅</button>
    </div>
  </div>
  <div v-else class="shell">
    <aside class="rail">
      <div class="brand-mark">议决时锁台</div>
      <div class="meta">{{ user.display || user.username }} · {{ user.role }}</div>
      <button class="nav-btn" v-for="n in nav" :key="n.id" :class="{active: page===n.id}" @click="go(n.id)">{{ n.title }}</button>
      <button class="btn ghost" style="margin-top:1rem;width:100%" @click="doLogout">退出</button>
    </aside>
    <main class="main">
      <div class="topbar">
        <h1>{{ title }}</h1>
        <div class="userbox">其它垂类行业 · web3 链上治理</div>
      </div>
      <component :is="page" :refresh-key="refreshKey" />
    </main>
  </div>`
}).mount("#app");
