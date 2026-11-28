window.VSStubs = {
  data() { return { rows: [], err: "", msg: "" }; },
  async mounted(){ await this.load(); },
  methods: {
    async load(){ try{ this.rows = await VSApi.stubs(); this.err=""; } catch(e){ this.err=e.message; } },
    async hit(name){
      try {
        if (name==='l1_rpc') await VSApi.stubL1();
        else await VSApi.stubOracle();
        this.msg = "意外成功";
      } catch(e){ this.err = e.message; this.msg=""; }
    }
  },
  template: `
  <div>
    <div class="msg err" v-if="err">{{ err }}</div>
    <div class="msg ok" v-if="msg">{{ msg }}</div>
    <div class="panel">
      <h2>外部空桩</h2>
      <div class="table-wrap">
        <table>
          <thead><tr><th>名称</th><th>标题</th><th>状态</th><th>说明</th><th></th></tr></thead>
          <tbody>
            <tr v-for="r in rows" :key="r.name">
              <td>{{ r.name }}</td><td>{{ r.title }}</td><td>{{ r.status }}</td><td>{{ r.note }}</td>
              <td><button class="btn ghost" @click="hit(r.name)">试调（期望 501）</button></td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>`
};
