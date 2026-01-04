import os
from datetime import datetime, date
from typing import Optional

from flask import Flask, jsonify, request, render_template, session, redirect
from flask_sqlalchemy import SQLAlchemy

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib.units import cm

db = SQLAlchemy()

def _normalize_db_url(url: str) -> str:
    # Render costuma fornecer postgres://; SQLAlchemy prefere postgresql://
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql://", 1)
    return url

def create_app() -> Flask:
    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-secret-change-me")

    db_url = os.environ.get("DATABASE_URL", "").strip()
    if db_url:
        app.config["SQLALCHEMY_DATABASE_URI"] = _normalize_db_url(db_url)
    else:
        app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///ata.db"

    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

    global ADMIN_PASSWORD
    ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin123##")

    db.init_app(app)

    # -------------------- MODELS --------------------
    class Ata(db.Model):
        __tablename__ = "atas"
        id = db.Column(db.Integer, primary_key=True)
        numero = db.Column(db.Integer, nullable=False)
        ano = db.Column(db.Integer, nullable=False)
        tipo = db.Column(db.String(80), nullable=False)
        data = db.Column(db.Date, nullable=False)
        local = db.Column(db.String(120), nullable=False)

        pauta = db.Column(db.Text, nullable=True)
        relato = db.Column(db.Text, nullable=True)
        deliberacoes = db.Column(db.Text, nullable=True)

        status = db.Column(db.String(20), nullable=False, default="aberta")  # aberta | fechada

        created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
        updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

        participantes = db.relationship("AtaParticipante", backref="ata", cascade="all, delete-orphan")
        encaminhamentos = db.relationship("Encaminhamento", backref="ata", cascade="all, delete-orphan")

    class AtaParticipante(db.Model):
        __tablename__ = "ata_participantes"
        id = db.Column(db.Integer, primary_key=True)
        ata_id = db.Column(db.Integer, db.ForeignKey("atas.id"), nullable=False)

        nome = db.Column(db.String(140), nullable=False)
        funcao = db.Column(db.String(120), nullable=True)

        presente = db.Column(db.Boolean, default=True, nullable=False)

        assinou = db.Column(db.Boolean, default=False, nullable=False)
        assinatura_nome = db.Column(db.String(140), nullable=True)
        assinado_em = db.Column(db.DateTime, nullable=True)

        observacoes = db.Column(db.Text, nullable=True)

        token = db.Column(db.String(64), unique=True, nullable=False, index=True)

        created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    class Encaminhamento(db.Model):
        __tablename__ = "encaminhamentos"
        id = db.Column(db.Integer, primary_key=True)
        ata_id = db.Column(db.Integer, db.ForeignKey("atas.id"), nullable=False)
        descricao = db.Column(db.String(400), nullable=False)
        responsavel = db.Column(db.String(140), nullable=False)
        prazo = db.Column(db.Date, nullable=False)
        status = db.Column(db.String(20), default="aberto", nullable=False)  # aberto|concluido
        created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    # -------------------- INIT DB --------------------
    with app.app_context():
        db.create_all()

    # -------------------- HELPERS --------------------
    def require_admin():
        if not session.get("admin_auth"):
            return jsonify({"ok": False, "error": "Acesso negado (Gestão)."}), 401
        return None

    def next_ata_number(ano: int) -> int:
        last = db.session.query(db.func.max(Ata.numero)).filter(Ata.ano == ano).scalar()
        return int(last or 0) + 1

    def to_date(s: str) -> date:
        return datetime.strptime(s, "%Y-%m-%d").date()

    # -------------------- PAGES --------------------
    @app.get("/")
    def home():
        return render_template("home.html")

    @app.get("/ajuda")
    def ajuda():
        return render_template("ajuda.html")

    @app.get("/gestao")
    def gestao_login():
        # sempre pede senha ao entrar na gestão
        session.pop("admin_auth", None)
        return render_template("gestao_login.html")

    @app.get("/gestao/painel")
    def gestao_painel():
        if not session.get("admin_auth"):
            return redirect("/gestao")
        return render_template("gestao_painel.html")

    @app.get("/gestao/atas/<int:ata_id>")
    def gestao_ata(ata_id: int):
        if not session.get("admin_auth"):
            return redirect("/gestao")
        ata = Ata.query.get_or_404(ata_id)
        return render_template("ata_edit.html", ata=ata)

    @app.get("/assinar/<token>")
    def assinar_page(token: str):
        vinc = AtaParticipante.query.filter_by(token=token).first()
        if not vinc:
            return render_template("base.html", title="Link inválido"), 404
        ata = Ata.query.get(vinc.ata_id)
        if not ata:
            return render_template("base.html", title="ATA não encontrada"), 404
        return render_template("assinar.html", ata=ata, vinculo=vinc)

    # -------------------- AUTH API --------------------
    @app.post("/api/auth/login")
    def api_login():
        payload = request.get_json(silent=True) or {}
        pw = (payload.get("password") or "").strip()
        if pw != ADMIN_PASSWORD:
            return jsonify({"ok": False, "error": "Senha incorreta."}), 401
        session["admin_auth"] = True
        return jsonify({"ok": True})

    @app.post("/api/auth/logout")
    def api_logout():
        session.pop("admin_auth", None)
        return jsonify({"ok": True})

    # -------------------- ATA API --------------------
    @app.get("/api/atas")
    def api_list_atas():
        auth = require_admin()
        if auth:
            return auth
        atas = Ata.query.order_by(Ata.ano.desc(), Ata.numero.desc()).all()
        out = []
        for a in atas:
            out.append({
                "id": a.id,
                "numero": a.numero,
                "ano": a.ano,
                "tipo": a.tipo,
                "data": a.data.strftime("%d/%m/%Y"),
                "local": a.local,
                "status": a.status,
            })
        return jsonify({"ok": True, "data": out})

    @app.post("/api/atas")
    def api_create_ata():
        auth = require_admin()
        if auth:
            return auth
        payload = request.get_json(silent=True) or {}

        tipo = (payload.get("tipo") or "").strip()
        data_s = (payload.get("data") or "").strip()
        local = (payload.get("local") or "").strip()

        if not (tipo and data_s and local):
            return jsonify({"ok": False, "error": "Campos obrigatórios: tipo, data, local."}), 400

        d = to_date(data_s)
        ano = d.year
        numero = next_ata_number(ano)

        ata = Ata(numero=numero, ano=ano, tipo=tipo, data=d, local=local, status="aberta")
        db.session.add(ata)
        db.session.commit()
        return jsonify({"ok": True, "id": ata.id})

    @app.get("/api/atas/<int:ata_id>")
    def api_get_ata(ata_id: int):
        auth = require_admin()
        if auth:
            return auth
        a = Ata.query.get_or_404(ata_id)
        return jsonify({"ok": True, "data": {
            "id": a.id,
            "numero": a.numero,
            "ano": a.ano,
            "tipo": a.tipo,
            "data": a.data.strftime("%Y-%m-%d"),
            "local": a.local,
            "pauta": a.pauta or "",
            "relato": a.relato or "",
            "deliberacoes": a.deliberacoes or "",
            "status": a.status,
        }})

    @app.put("/api/atas/<int:ata_id>")
    def api_update_ata(ata_id: int):
        auth = require_admin()
        if auth:
            return auth
        a = Ata.query.get_or_404(ata_id)
        if a.status == "fechada":
            return jsonify({"ok": False, "error": "ATA fechada. Edição bloqueada."}), 400

        payload = request.get_json(silent=True) or {}
        a.pauta = payload.get("pauta", a.pauta)
        a.relato = payload.get("relato", a.relato)
        a.deliberacoes = payload.get("deliberacoes", a.deliberacoes)
        db.session.commit()
        return jsonify({"ok": True})

    @app.post("/api/atas/<int:ata_id>/fechar")
    def api_fechar_ata(ata_id: int):
        auth = require_admin()
        if auth:
            return auth
        a = Ata.query.get_or_404(ata_id)
        a.status = "fechada"
        db.session.commit()
        return jsonify({"ok": True})

    # -------------------- PARTICIPANTES --------------------
    @app.get("/api/atas/<int:ata_id>/participantes")
    def api_list_part(ata_id: int):
        auth = require_admin()
        if auth:
            return auth
        parts = AtaParticipante.query.filter_by(ata_id=ata_id).order_by(AtaParticipante.created_at.asc()).all()
        out = []
        for p in parts:
            out.append({
                "id": p.id,
                "nome": p.nome,
                "funcao": p.funcao or "",
                "presente": p.presente,
                "assinou": p.assinou,
                "assinatura_nome": p.assinatura_nome or "",
                "assinado_em": p.assinado_em.isoformat() if p.assinado_em else None,
                "token": p.token,
            })
        return jsonify({"ok": True, "data": out})

    @app.post("/api/atas/<int:ata_id>/participantes")
    def api_add_part(ata_id: int):
        auth = require_admin()
        if auth:
            return auth
        a = Ata.query.get_or_404(ata_id)
        if a.status == "fechada":
            return jsonify({"ok": False, "error": "ATA fechada. Não é possível adicionar participantes."}), 400

        payload = request.get_json(silent=True) or {}
        nome = (payload.get("nome") or "").strip()
        funcao = (payload.get("funcao") or "").strip() or None

        if not nome:
            return jsonify({"ok": False, "error": "Nome é obrigatório."}), 400

        token = os.urandom(24).hex()
        p = AtaParticipante(ata_id=ata_id, nome=nome, funcao=funcao, token=token)
        db.session.add(p)
        db.session.commit()
        return jsonify({"ok": True})

    # -------------------- ENCAMINHAMENTOS --------------------
    @app.get("/api/atas/<int:ata_id>/encaminhamentos")
    def api_list_enc(ata_id: int):
        auth = require_admin()
        if auth:
            return auth
        encs = Encaminhamento.query.filter_by(ata_id=ata_id).order_by(Encaminhamento.created_at.asc()).all()
        out = []
        for e in encs:
            out.append({
                "id": e.id,
                "descricao": e.descricao,
                "responsavel": e.responsavel,
                "prazo": e.prazo.strftime("%d/%m/%Y"),
                "status": e.status
            })
        return jsonify({"ok": True, "data": out})

    @app.post("/api/atas/<int:ata_id>/encaminhamentos")
    def api_add_enc(ata_id: int):
        auth = require_admin()
        if auth:
            return auth
        a = Ata.query.get_or_404(ata_id)
        if a.status == "fechada":
            return jsonify({"ok": False, "error": "ATA fechada. Não é possível adicionar encaminhamentos."}), 400

        payload = request.get_json(silent=True) or {}
        descricao = (payload.get("descricao") or "").strip()
        responsavel = (payload.get("responsavel") or "").strip()
        prazo_s = (payload.get("prazo") or "").strip()

        if not (descricao and responsavel and prazo_s):
            return jsonify({"ok": False, "error": "Descrição, responsável e prazo são obrigatórios."}), 400

        e = Encaminhamento(ata_id=ata_id, descricao=descricao, responsavel=responsavel, prazo=to_date(prazo_s))
        db.session.add(e)
        db.session.commit()
        return jsonify({"ok": True})

    @app.delete("/api/encaminhamentos/<int:enc_id>")
    def api_del_enc(enc_id: int):
        auth = require_admin()
        if auth:
            return auth
        e = Encaminhamento.query.get_or_404(enc_id)
        ata = Ata.query.get(e.ata_id)
        if ata and ata.status == "fechada":
            return jsonify({"ok": False, "error": "ATA fechada. Exclusão bloqueada."}), 400
        db.session.delete(e)
        db.session.commit()
        return jsonify({"ok": True})

    # -------------------- ASSINAR (PROFESSOR) --------------------
    @app.post("/api/assinar/<token>")
    def api_assinar(token: str):
        vinc = AtaParticipante.query.filter_by(token=token).first()
        if not vinc:
            return jsonify({"ok": False, "error": "Link inválido."}), 404

        ata = Ata.query.get(vinc.ata_id)
        if not ata:
            return jsonify({"ok": False, "error": "ATA não encontrada."}), 404

        payload = request.get_json(silent=True) or {}
        assinatura_nome = (payload.get("assinatura_nome") or "").strip()
        presente = bool(payload.get("presente", True))
        observacoes = (payload.get("observacoes") or "").strip() or None

        if vinc.assinou:
            return jsonify({"ok": False, "error": "Este link já foi usado para assinar."}), 400

        if not assinatura_nome:
            return jsonify({"ok": False, "error": "Nome da assinatura é obrigatório."}), 400

        vinc.presente = presente
        vinc.assinou = True
        vinc.assinatura_nome = assinatura_nome
        vinc.assinado_em = datetime.utcnow()
        vinc.observacoes = observacoes
        db.session.commit()

        return jsonify({"ok": True})

    # -------------------- PDF --------------------
    @app.get("/api/atas/<int:ata_id>/pdf")
    def api_pdf(ata_id: int):
        auth = require_admin()
        if auth:
            return auth
        a = Ata.query.get_or_404(ata_id)

        # gerar PDF em memória/arquivo temporário
        import io
        buff = io.BytesIO()
        c = canvas.Canvas(buff, pagesize=A4)
        W, H = A4

        x = 2*cm
        y = H - 2*cm

        def line(txt, size=11, gap=14):
            nonlocal y
            c.setFont("Helvetica", size)
            for part in txt.split("\n"):
                c.drawString(x, y, part[:120])
                y -= gap
                if y < 2*cm:
                    c.showPage()
                    y = H - 2*cm

        c.setFont("Helvetica-Bold", 14)
        c.drawString(x, y, "ATA DIGITAL - ESCOLA (PEI)")
        y -= 18

        c.setFont("Helvetica", 11)
        line(f"ATA {a.numero:03d}/{a.ano}  •  Tipo: {a.tipo}")
        line(f"Data: {a.data.strftime('%d/%m/%Y')}  •  Local: {a.local}")
        line(f"Status: {a.status.upper()}")
        y -= 6

        c.setFont("Helvetica-Bold", 12)
        line("Pauta:", 12, 16)
        c.setFont("Helvetica", 11)
        line(a.pauta or "—")
        y -= 6

        c.setFont("Helvetica-Bold", 12)
        line("Relato:", 12, 16)
        c.setFont("Helvetica", 11)
        line(a.relato or "—")
        y -= 6

        c.setFont("Helvetica-Bold", 12)
        line("Deliberações / Encaminhamentos (texto):", 12, 16)
        c.setFont("Helvetica", 11)
        line(a.deliberacoes or "—")
        y -= 6

        c.setFont("Helvetica-Bold", 12)
        line("Encaminhamentos:", 12, 16)
        c.setFont("Helvetica", 10)
        encs = Encaminhamento.query.filter_by(ata_id=a.id).order_by(Encaminhamento.created_at.asc()).all()
        if encs:
            for e in encs:
                line(f"- {e.descricao} | Resp.: {e.responsavel} | Prazo: {e.prazo.strftime('%d/%m/%Y')} | {e.status}")
        else:
            line("—")

        y -= 6
        c.setFont("Helvetica-Bold", 12)
        line("Participantes / Assinaturas:", 12, 16)
        c.setFont("Helvetica", 10)

        parts = AtaParticipante.query.filter_by(ata_id=a.id).order_by(AtaParticipante.created_at.asc()).all()
        if parts:
            for p in parts:
                ass = p.assinatura_nome if p.assinou else "PENDENTE"
                pres = "Presente" if p.presente else "Ausente"
                when = p.assinado_em.strftime("%d/%m/%Y %H:%M") if p.assinado_em else ""
                line(f"- {p.nome} ({p.funcao or '—'}) | {pres} | Ass: {ass} {when}")
                if p.observacoes:
                    line(f"  Obs.: {p.observacoes}", 10, 12)
        else:
            line("—")

        c.showPage()
        c.save()
        buff.seek(0)

        from flask import send_file
        filename = f"ATA_{a.numero:03d}_{a.ano}.pdf"
        return send_file(buff, mimetype="application/pdf", as_attachment=False, download_name=filename)

    return app

app = create_app()

if __name__ == "__main__":
    app.run(debug=True, port=int(os.environ.get("PORT", "5000")))
