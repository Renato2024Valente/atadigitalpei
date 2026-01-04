(function(){
  const ATA_ID = window.ATA_ID;
  const STATUS = window.ATA_STATUS;

  const msg = document.getElementById("msg");
  function show(kind, text){
    msg.classList.remove("d-none","alert-success","alert-danger","alert-warning","alert-info");
    msg.classList.add("alert", `alert-${kind}`);
    msg.textContent = text;
  }
  function hide(){ msg.classList.add("d-none"); }

  // Save ata content
  const formAta = document.getElementById("formAta");
  formAta.addEventListener("submit", async (e)=>{
    e.preventDefault();
    if(STATUS === "fechada") return;
    const fd = new FormData(formAta);
    const payload = Object.fromEntries(fd.entries());

    const res = await fetch(`/api/atas/${ATA_ID}`, {
      method: "PUT",
      headers: {"Content-Type":"application/json"},
      body: JSON.stringify(payload)
    });
    const data = await res.json();
    if(!data.ok){
      show("danger", data.error || "Erro ao salvar.");
      return;
    }
    show("success", "Salvo!");
    setTimeout(()=>hide(), 800);
  });

  // Participants
  const tbodyPart = document.getElementById("tbodyPart");
  const formPart = document.getElementById("formPart");

  function partRow(p){
    const pres = p.presente ? `<span class="badge bg-success">Presente</span>` : `<span class="badge bg-secondary">Ausente</span>`;
    const ass = p.assinou ? `<span class="badge bg-success">Assinado</span>` : `<span class="badge bg-warning text-dark">Pendente</span>`;
    const link = `${location.origin}/assinar/${p.token}`;
    return `
      <tr>
        <td>
          <div class="fw-semibold">${p.nome}</div>
          <div class="small text-secondary">${p.funcao || ""}</div>
        </td>
        <td>${pres}</td>
        <td class="vstack gap-1">
          <div>${ass}</div>
          <div class="small text-secondary">${p.assinatura_nome || ""}</div>
          <button class="btn btn-sm btn-outline-light" type="button" data-link="${link}" onclick="navigator.clipboard.writeText(this.dataset.link); this.textContent='Copiado!'; setTimeout(()=>this.textContent='Copiar link',800);">Copiar link</button>
        </td>
      </tr>
    `;
  }

  async function loadParts(){
    const res = await fetch(`/api/atas/${ATA_ID}/participantes`);
    const data = await res.json();
    if(!data.ok){
      tbodyPart.innerHTML = `<tr><td colspan="3" class="text-center text-secondary">Erro ao carregar participantes.</td></tr>`;
      return;
    }
    tbodyPart.innerHTML = (data.data || []).map(partRow).join("") || `
      <tr><td colspan="3" class="text-center text-secondary">Nenhum participante ainda.</td></tr>
    `;
  }

  formPart.addEventListener("submit", async (e)=>{
    e.preventDefault();
    if(STATUS === "fechada") return;
    const fd = new FormData(formPart);
    const payload = Object.fromEntries(fd.entries());

    const res = await fetch(`/api/atas/${ATA_ID}/participantes`, {
      method: "POST",
      headers: {"Content-Type":"application/json"},
      body: JSON.stringify(payload)
    });
    const data = await res.json();
    if(!data.ok){
      alert(data.error || "Erro ao adicionar.");
      return;
    }
    formPart.reset();
    await loadParts();
  });

  // Encaminhamentos
  const tbodyEnc = document.getElementById("tbodyEnc");
  const formEnc = document.getElementById("formEnc");

  function encRow(e){
    return `
      <tr>
        <td>${e.descricao}</td>
        <td>${e.responsavel}</td>
        <td>${e.prazo}</td>
        <td>${e.status === "aberto" ? `<span class="badge bg-warning text-dark">Aberto</span>` : `<span class="badge bg-success">Concluído</span>`}</td>
        <td>
          ${STATUS === "fechada" ? "" : `<button class="btn btn-sm btn-outline-danger" data-id="${e.id}">Excluir</button>`}
        </td>
      </tr>
    `;
  }

  async function loadEnc(){
    const res = await fetch(`/api/atas/${ATA_ID}/encaminhamentos`);
    const data = await res.json();
    if(!data.ok){
      tbodyEnc.innerHTML = `<tr><td colspan="5" class="text-center text-secondary">Erro ao carregar.</td></tr>`;
      return;
    }
    tbodyEnc.innerHTML = (data.data || []).map(encRow).join("") || `
      <tr><td colspan="5" class="text-center text-secondary">Nenhum encaminhamento.</td></tr>
    `;
  }

  formEnc.addEventListener("submit", async (e)=>{
    e.preventDefault();
    if(STATUS === "fechada") return;
    const fd = new FormData(formEnc);
    const payload = Object.fromEntries(fd.entries());

    const res = await fetch(`/api/atas/${ATA_ID}/encaminhamentos`, {
      method: "POST",
      headers: {"Content-Type":"application/json"},
      body: JSON.stringify(payload)
    });
    const data = await res.json();
    if(!data.ok){
      alert(data.error || "Erro ao adicionar.");
      return;
    }
    formEnc.reset();
    await loadEnc();
  });

  tbodyEnc.addEventListener("click", async (e)=>{
    const btn = e.target.closest("button[data-id]");
    if(!btn) return;
    if(!confirm("Excluir este encaminhamento?")) return;
    const id = btn.getAttribute("data-id");
    const res = await fetch(`/api/encaminhamentos/${id}`, { method: "DELETE" });
    const data = await res.json();
    if(!data.ok){
      alert(data.error || "Erro.");
      return;
    }
    await loadEnc();
  });

  // Fechar ATA
  const btnFechar = document.getElementById("btnFechar");
  if(btnFechar){
    btnFechar.addEventListener("click", async ()=>{
      if(!confirm("Fechar ATA? Depois disso, não poderá editar (mantém validade).")) return;
      const res = await fetch(`/api/atas/${ATA_ID}/fechar`, { method: "POST" });
      const data = await res.json();
      if(!data.ok){
        alert(data.error || "Erro.");
        return;
      }
      window.location.reload();
    });
  }

  loadParts();
  loadEnc();
})();
