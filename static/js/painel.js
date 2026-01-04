(function(){
  const tbody = document.getElementById("tbody");
  const msg = document.getElementById("msg");

  function show(kind, text){
    msg.classList.remove("d-none","alert-success","alert-danger","alert-warning","alert-info");
    msg.classList.add("alert", `alert-${kind}`);
    msg.textContent = text;
  }
  function hide(){ msg.classList.add("d-none"); }

  function badge(status){
    if(status === "aberta") return `<span class="badge bg-success">Aberta</span>`;
    if(status === "fechada") return `<span class="badge bg-secondary">Fechada</span>`;
    return `<span class="badge bg-info">${status}</span>`;
  }

  function row(a){
    return `
      <tr>
        <td class="fw-bold">${a.numero}/${a.ano}</td>
        <td>${a.tipo}</td>
        <td>${a.data}</td>
        <td>${a.local}</td>
        <td>${badge(a.status)}</td>
        <td class="d-flex gap-2 flex-wrap">
          <a class="btn btn-sm btn-outline-light" href="/gestao/atas/${a.id}">Editar</a>
          <a class="btn btn-sm btn-outline-info" href="/api/atas/${a.id}/pdf" target="_blank">PDF</a>
        </td>
      </tr>
    `;
  }

  async function load(){
    const res = await fetch("/api/atas");
    const data = await res.json();
    if(!data.ok){
      show("danger", data.error || "Erro ao carregar.");
      return;
    }
    hide();
    tbody.innerHTML = (data.data || []).map(row).join("") || `
      <tr><td colspan="6" class="text-center text-secondary">Nenhuma ata ainda.</td></tr>
    `;
  }

  // modal
  const modalEl = document.getElementById("modalNova");
  const modal = new bootstrap.Modal(modalEl);
  document.getElementById("btnNova").addEventListener("click", ()=> modal.show());

  document.getElementById("formNova").addEventListener("submit", async (e)=>{
    e.preventDefault();
    const fd = new FormData(e.target);
    const payload = Object.fromEntries(fd.entries());

    try{
      const res = await fetch("/api/atas", {
        method: "POST",
        headers: {"Content-Type":"application/json"},
        body: JSON.stringify(payload)
      });
      const data = await res.json();
      if(!data.ok){
        show("danger", data.error || "Erro ao criar.");
        return;
      }
      modal.hide();
      await load();
      window.location.href = `/gestao/atas/${data.id}`;
    }catch(err){
      show("danger", "Falha de conexão.");
    }
  });

  load();
})();
