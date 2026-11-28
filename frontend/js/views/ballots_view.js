window.VSBallots = {
  data() {
    return { rows: [], err: "", form: { code: "", proposal_id: 1, voter: "0xBBB2", choice: "yes", note: "" } };
  },
  async mounted(){ await this.load(); },
  methods: {
    async load(){ try{ this.rows = await VSApi.ballots(); this.err=""; } catch(e){ this.err=e.message; } },
    async cast(){ try{ await VSApi.castBallot(this.form); await this.load(); } catch(e){ this.err=e.message; } },
  },
  template: `
  <div>
    <div class="msg err" v-if="err">{{ err }}</div>
    <div class="panel">
      <h2>投票</h2>
      <div class="form-row">
        <div class="field"><label>票号</label><input v-model="form.code" /></div>
        <div class="field"><label>提案 ID</label><input type="number" v-model.number="form.proposal_id" /></div>
        <div class="field"><label>投票地址</label><input v-model="form.voter" /></div>
        <div class="field"><label>选择</label>
          <select v-model="form.choice"><option>yes</option><option>no</option><option>abstain</option></select>
        </div>
      </div>
      <button class="btn" @click="cast">提交选票</button>
    </div>
    <div class="panel">
      <h2>选票</h2>
      <div class="table-wrap">
        <table>
          <thead><tr><th>票号</th><th>提案</th><th>地址</th><th>选择</th><th>算力</th></tr></thead>
          <tbody>
            <tr v-for="r in rows" :key="r.id">
              <td>{{ r.code }}</td><td>{{ r.proposal_id }}</td><td>{{ r.voter }}</td><td>{{ r.choice }}</td><td>{{ r.power }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>`
};
