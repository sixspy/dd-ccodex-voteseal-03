window.VSTimelock = {
  data() {
    return { rows: [], err: "", form: { code: "", proposal_id: 2, note: "" } };
  },
  async mounted(){ await this.load(); },
  methods: {
    async load(){ try{ this.rows = await VSApi.timelock(); this.err=""; } catch(e){ this.err=e.message; } },
    async enqueue(){ try{ await VSApi.enqueue(this.form); await this.load(); } catch(e){ this.err=e.message; } },
    async ready(id){ try{ await VSApi.markReady(id); await this.load(); } catch(e){ this.err=e.message; } },
    async cancel(id){ try{ await VSApi.cancelQueue(id); await this.load(); } catch(e){ this.err=e.message; } },
    fmt(ts){ return ts ? new Date(ts*1000).toLocaleString() : "-"; }
  },
  template: `
  <div>
    <div class="msg err" v-if="err">{{ err }}</div>
    <div class="panel">
      <h2>入队时锁</h2>
      <div class="form-row">
        <div class="field"><label>编号</label><input v-model="form.code" /></div>
        <div class="field"><label>已通过提案 ID</label><input type="number" v-model.number="form.proposal_id" /></div>
      </div>
      <button class="btn" @click="enqueue">入队</button>
    </div>
    <div class="panel">
      <h2>时锁队列</h2>
      <div class="table-wrap">
        <table>
          <thead><tr><th>队列号</th><th>提案</th><th>提案排队态</th><th>状态</th><th>ETA</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="r in rows" :key="r.id">
              <td>{{ r.code }}</td><td>{{ r.proposal_code || r.proposal_id }}</td>
              <td>
                <span class="tag" :class="r.enqueue_ledger_ok===false?'bad':''">{{ r.proposal_status }}</span>
                <span class="tag bad" v-if="r.enqueue_ledger_ok===false">账实不符</span>
              </td>
              <td><span class="tag" :class="r.status==='ready'?'ok':(r.status==='queued'?'warn':'')">{{ r.status }}</span></td>
              <td>{{ fmt(r.eta_at) }}</td>
              <td>
                <button class="btn ghost" v-if="r.status==='queued'" @click="ready(r.id)">标为可执行</button>
                <button class="btn ghost" v-if="['queued','ready'].includes(r.status)" @click="cancel(r.id)">取消</button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>`
};
