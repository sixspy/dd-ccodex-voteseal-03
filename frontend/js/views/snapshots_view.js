window.VSSnapshots = {
  data() {
    return { rows: [], detail: null, err: "", form: { code: "", council_id: 1, block_label: "", note: "" } };
  },
  async mounted(){ await this.load(); },
  methods: {
    async load(){ try{ this.rows = await VSApi.snapshots(); this.err=""; } catch(e){ this.err=e.message; } },
    async create(){ try{ await VSApi.createSnapshot(this.form); await this.load(); } catch(e){ this.err=e.message; } },
    async freeze(id){ try{ await VSApi.freezeSnapshot(id); await this.load(); } catch(e){ this.err=e.message; } },
    async voidSnap(id){ try{ await VSApi.voidSnapshot(id); await this.load(); } catch(e){ this.err=e.message; } },
    async open(id){ try{ this.detail = await VSApi.getSnapshot(id); } catch(e){ this.err=e.message; } },
  },
  template: `
  <div>
    <div class="msg err" v-if="err">{{ err }}</div>
    <div class="panel">
      <h2>起草快照</h2>
      <div class="form-row">
        <div class="field"><label>编号</label><input v-model="form.code" /></div>
        <div class="field"><label>议事会 ID</label><input type="number" v-model.number="form.council_id" /></div>
        <div class="field"><label>区块标签</label><input v-model="form.block_label" /></div>
      </div>
      <button class="btn" @click="create">生成草稿</button>
    </div>
    <div class="panel">
      <h2>快照列表</h2>
      <div class="table-wrap">
        <table>
          <thead><tr><th>编号</th><th>议事会</th><th>区块</th><th>总算力</th><th>状态</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="r in rows" :key="r.id">
              <td>{{ r.code }}</td><td>{{ r.council_id }}</td><td>{{ r.block_label }}</td><td>{{ r.total_power }}</td>
              <td><span class="tag" :class="r.status==='frozen'?'ok':(r.status==='draft'?'warn':'bad')">{{ r.status }}</span></td>
              <td>
                <button class="btn ghost" @click="open(r.id)">明细</button>
                <button class="btn ghost" v-if="r.status==='draft'" @click="freeze(r.id)">冻结</button>
                <button class="btn ghost" v-if="r.status!=='void'" @click="voidSnap(r.id)">作废</button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
    <div class="panel" v-if="detail">
      <h2>快照明细 {{ detail.code }}</h2>
      <div class="table-wrap">
        <table>
          <thead><tr><th>地址</th><th>算力</th></tr></thead>
          <tbody><tr v-for="x in detail.rows" :key="x.address"><td>{{ x.address }}</td><td>{{ x.power }}</td></tr></tbody>
        </table>
      </div>
    </div>
  </div>`
};
