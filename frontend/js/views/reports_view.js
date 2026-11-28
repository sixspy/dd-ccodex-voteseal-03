window.VSReports = {
  data() {
    return { funnel: null, water: null, conc: null, latency: null, err: "" };
  },
  async mounted() {
    await this.load();
  },
  methods: {
    async load() {
      try {
        this.funnel = await VSApi.reportFunnel();
        this.water = await VSApi.reportWaterline();
        this.conc = await VSApi.reportConcentration();
        this.latency = await VSApi.reportLatency();
        this.err = "";
      } catch (e) {
        this.err = e.message;
      }
    },
  },
  template: `
  <div>
    <div class="msg err" v-if="err">{{ err }}</div>
    <div class="panel" v-if="funnel">
      <h2>提案漏斗</h2>
      <div class="grid-cards">
        <div class="stat" v-for="s in funnel.stages" :key="s.status">
          <div class="k">{{ s.status }}</div>
          <div class="v">{{ s.count }}</div>
        </div>
      </div>
      <p class="msg">合计 {{ funnel.total }}</p>
    </div>
    <div class="panel" v-if="water">
      <h2>时锁水位</h2>
      <p>已过 ETA 仍排队：{{ water.queued_past_eta }}</p>
      <div class="table-wrap">
        <table>
          <thead><tr><th>状态</th><th>数量</th><th>最早 ETA</th><th>最晚 ETA</th></tr></thead>
          <tbody>
            <tr v-for="r in water.by_status" :key="r.status">
              <td>{{ r.status }}</td><td>{{ r.count }}</td>
              <td>{{ r.min_eta }}</td><td>{{ r.max_eta }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
    <div class="panel" v-if="conc">
      <h2>算力集中度</h2>
      <p>活跃委托人 {{ conc.active_delegates }} · 赫芬达尔 {{ conc.herfindahl }}</p>
      <div class="table-wrap">
        <table>
          <thead><tr><th>名次</th><th>地址</th><th>名称</th><th>算力</th><th>占比</th><th>累计</th></tr></thead>
          <tbody>
            <tr v-for="t in conc.top" :key="t.rank">
              <td>{{ t.rank }}</td><td>{{ t.address }}</td><td>{{ t.display_name }}</td>
              <td>{{ t.voting_power }}</td><td>{{ t.share }}</td><td>{{ t.cumulative_share }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
    <div class="panel" v-if="latency">
      <h2>执行时延</h2>
      <p>样本 {{ latency.count }} · 平均 {{ latency.avg_latency_secs }} 秒 · 最大 {{ latency.max_latency_secs }}</p>
      <div class="table-wrap">
        <table>
          <thead><tr><th>时锁</th><th>提案</th><th>时延秒</th></tr></thead>
          <tbody>
            <tr v-for="i in latency.items" :key="i.code">
              <td>{{ i.code }}</td><td>{{ i.proposal_id }}</td><td>{{ i.latency_secs }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>`,
};
