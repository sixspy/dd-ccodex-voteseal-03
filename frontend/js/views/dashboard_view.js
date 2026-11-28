window.VSDashboard = {
  props: ["refreshKey"],
  data() { return { d: null, err: "" }; },
  watch: { refreshKey() { this.load(); } },
  async mounted() { await this.load(); },
  methods: {
    async load() {
      try { this.d = await VSApi.dashboard(); this.err = ""; }
      catch (e) { this.err = e.message; }
    }
  },
  template: `
  <div>
    <div class="msg err" v-if="err">{{ err }}</div>
    <div class="grid-cards" v-if="d">
      <div class="stat" v-for="(v,k) in {
        '议事会': d.councils,
        '活跃委托人': d.active_delegates,
        '冻结快照': d.frozen_snapshots,
        '时锁排队': d.timelock_queued,
        '可执行': d.timelock_ready,
        '执行回执': d.receipts,
        '否决': d.vetoes,
        '争用锁': d.open_locks
      }" :key="k"><div class="k">{{ k }}</div><div class="v">{{ v }}</div></div>
    </div>
    <div class="panel" v-if="d">
      <h2>骨架</h2>
      <p>{{ d.skeleton }}</p>
      <p class="msg">领域 {{ d.domain }} · {{ d.sub }}</p>
      <h2>提案状态分布</h2>
      <div class="grid-cards">
        <div class="stat" v-for="(v,k) in d.proposals_by_status" :key="k">
          <div class="k">{{ k }}</div><div class="v">{{ v }}</div>
        </div>
      </div>
    </div>
  </div>`
};
