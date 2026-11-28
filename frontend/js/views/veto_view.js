window.VSVeto = {
  data() {
    return { rows: [], err: "", form: { code: "", proposal_id: 1, queue_id: null, reason: "" } };
  },
  async mounted(){ await this.load(); },
  methods: {
    async load(){ try{ this.rows = await VSApi.vetoes(); this.err=""; } catch(e){ this.err=e.message; } },
    async run(){
      const body = Object.assign({}, this.form);
      if (body.queue_id === "" || body.queue_id === null) delete body.queue_id;
      try{ await VSApi.veto(body); await this.load(); } catch(e){ this.err=e.message; }
    },
  },
  template: `
  <div>
    <div class="msg err" v-if="err">{{ err }}</div>
    <div class="panel">
      <h2>监护否决</h2>
      <div class="form-row">
        <div class="field"><label>否决号</label><input v-model="form.code" /></div>
        <div class="field"><label>提案 ID</label><input type="number" v-model.number="form.proposal_id" /></div>
        <div class="field"><label>时锁 ID（可选）</label><input type="number" v-model.number="form.queue_id" /></div>
      </div>
      <div class="field"><label>原因</label><textarea v-model="form.reason"></textarea></div>
      <button class="btn" @click="run">否决</button>
    </div>
    <div class="panel">
      <h2>否决记录</h2>
      <div class="table-wrap">
        <table>
          <thead><tr><th>编号</th><th>提案</th><th>队列</th><th>监护</th><th>原因</th></tr></thead>
          <tbody>
            <tr v-for="r in rows" :key="r.id">
              <td>{{ r.code }}</td><td>{{ r.proposal_id }}</td><td>{{ r.queue_id }}</td><td>{{ r.guardian }}</td><td>{{ r.reason }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>`
};
