window.VSPower = {
  data() {
    return {
      delegates: [], delegations: [], err: "",
      dlg: { code: "", from_address: "", to_address: "", amount: 10, note: "" },
      dep: { address: "", display_name: "", voting_power: 100, note: "" }
    };
  },
  async mounted(){ await this.load(); },
  methods: {
    async load(){
      try {
        this.delegates = await VSApi.delegates();
        this.delegations = await VSApi.delegations();
        this.err="";
      } catch(e){ this.err=e.message; }
    },
    async saveDelegate(){ try{ await VSApi.upsertDelegate(this.dep); await this.load(); } catch(e){ this.err=e.message; } },
    async createDlg(){ try{ await VSApi.createDelegation(this.dlg); await this.load(); } catch(e){ this.err=e.message; } },
    async revoke(code){ try{ await VSApi.revokeDelegation(code); await this.load(); } catch(e){ this.err=e.message; } },
  },
  template: `
  <div>
    <div class="msg err" v-if="err">{{ err }}</div>
    <div class="panel">
      <h2>登记 / 更新委托人</h2>
      <div class="form-row">
        <div class="field"><label>地址</label><input v-model="dep.address" /></div>
        <div class="field"><label>显示名</label><input v-model="dep.display_name" /></div>
        <div class="field"><label>算力</label><input type="number" v-model.number="dep.voting_power" /></div>
      </div>
      <button class="btn" @click="saveDelegate">保存</button>
    </div>
    <div class="panel">
      <h2>委托算力</h2>
      <div class="table-wrap">
        <table>
          <thead><tr><th>地址</th><th>名称</th><th>算力</th><th>状态</th></tr></thead>
          <tbody>
            <tr v-for="d in delegates" :key="d.id">
              <td>{{ d.address }}</td><td>{{ d.display_name }}</td><td>{{ d.voting_power }}</td>
              <td><span class="tag" :class="d.status==='active'?'ok':'warn'">{{ d.status }}</span></td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
    <div class="panel">
      <h2>发起委托</h2>
      <div class="form-row">
        <div class="field"><label>单号</label><input v-model="dlg.code" /></div>
        <div class="field"><label>从</label><input v-model="dlg.from_address" /></div>
        <div class="field"><label>到</label><input v-model="dlg.to_address" /></div>
        <div class="field"><label>数量</label><input type="number" v-model.number="dlg.amount" /></div>
      </div>
      <button class="btn" @click="createDlg">委托</button>
      <h2 style="margin-top:1rem">委托记录</h2>
      <div class="table-wrap">
        <table>
          <thead><tr><th>单号</th><th>从</th><th>到</th><th>数量</th><th>状态</th><th></th></tr></thead>
          <tbody>
            <tr v-for="r in delegations" :key="r.id">
              <td>{{ r.code }}</td><td>{{ r.from_address }}</td><td>{{ r.to_address }}</td><td>{{ r.amount }}</td>
              <td>{{ r.status }}</td>
              <td><button class="btn ghost" v-if="r.status==='active'" @click="revoke(r.code)">撤销</button></td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>`
};
