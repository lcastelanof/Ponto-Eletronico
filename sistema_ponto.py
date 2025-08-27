import sys
import sqlite3
from datetime import datetime, timedelta
import os
import hashlib
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QListWidget, QStackedWidget, QLineEdit,
    QMessageBox, QInputDialog, QTableWidget, QTableWidgetItem, QComboBox,
    QGroupBox, QFormLayout, QListWidgetItem
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon

# ================= CONFIGURAÇÕES =================
def get_db_connection():
    """Cria e retorna uma conexão com o banco de dados"""
    conn = sqlite3.connect("ponto.db")
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Inicializa o banco de dados com as tabelas necessárias"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Tabela de setores
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS setores (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nome TEXT NOT NULL UNIQUE
    )
    """)
    
    # Tabela de membros (agora com setor)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS membros (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nome TEXT NOT NULL,
        setor_id INTEGER,
        data_cadastro TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(setor_id) REFERENCES setores(id)
    )
    """)

    # Tabela de registros
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS registros (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        membro_id INTEGER,
        entrada TEXT,
        saida TEXT,
        FOREIGN KEY(membro_id) REFERENCES membros(id)
    )
    """)
    
    # Tabela de configurações (para senha admin)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS config (
        chave TEXT PRIMARY KEY,
        valor TEXT
    )
    """)
    
    # Inserir senha admin padrão se não existir
    cursor.execute("SELECT valor FROM config WHERE chave = 'senha_admin'")
    if not cursor.fetchone():
        senha_padrao = hashlib.sha256("admin123".encode()).hexdigest()
        cursor.execute("INSERT INTO config (chave, valor) VALUES ('senha_admin', ?)", 
                      (senha_padrao,))
    
    # Inserir setores padrão se não existirem
    cursor.execute("SELECT COUNT(*) as count FROM setores")
    if cursor.fetchone()["count"] == 0:
        setores_padrao = ["Administração", "Produção", "Vendas", "TI", "RH"]
        for setor in setores_padrao:
            cursor.execute("INSERT INTO setores (nome) VALUES (?)", (setor,))
    
    conn.commit()
    conn.close()

# Inicializar o banco de dados
init_db()

# ================= TELAS =================
class TelaPonto(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout()
        layout.addWidget(QLabel("📋 Registro de Ponto"))
        
        # Filtro por setor
        filtro_layout = QHBoxLayout()
        filtro_layout.addWidget(QLabel("Filtrar por setor:"))
        
        self.combo_setores = QComboBox()
        self.carregar_setores()
        self.combo_setores.currentIndexChanged.connect(self.atualizar_lista)
        filtro_layout.addWidget(self.combo_setores)
        
        filtro_layout.addStretch()
        layout.addLayout(filtro_layout)

        # Lista de membros
        self.lista_membros = QListWidget()
        self.atualizar_lista()
        layout.addWidget(self.lista_membros)

        # Botões de entrada/saída
        botoes = QHBoxLayout()
        btn_entrada = QPushButton("Registrar Entrada")
        btn_saida = QPushButton("Registrar Saída")
        btn_entrada.clicked.connect(self.registrar_entrada)
        btn_saida.clicked.connect(self.registrar_saida)
        botoes.addWidget(btn_entrada)
        botoes.addWidget(btn_saida)

        layout.addLayout(botoes)
        self.setLayout(layout)
    
    def carregar_setores(self):
        """Carrega os setores no combobox"""
        self.combo_setores.clear()
        self.combo_setores.addItem("Todos os setores", 0)
        
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id, nome FROM setores ORDER BY nome")
        
        for setor in cursor.fetchall():
            self.combo_setores.addItem(setor["nome"], setor["id"])
        
        conn.close()

    def verificar_ponto_aberto(self, membro_id):
        """Verifica se o membro tem ponto aberto (entrada sem saída)"""
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM registros WHERE membro_id=? AND saida IS NULL", (membro_id,))
        resultado = cursor.fetchone() is not None
        conn.close()
        return resultado

    def atualizar_lista(self):
        """Atualiza la lista de membros, filtrando por setor se necessário"""
        self.lista_membros.clear()
        
        setor_id = self.combo_setores.currentData()
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        if setor_id == 0:  # Todos os setores
            cursor.execute("""
                SELECT m.id, m.nome, s.nome as setor 
                FROM membros m 
                LEFT JOIN setores s ON m.setor_id = s.id 
                ORDER BY m.nome
            """)
        else:  # Setor específico
            cursor.execute("""
                SELECT m.id, m.nome, s.nome as setor 
                FROM membros m 
                LEFT JOIN setores s ON m.setor_id = s.id 
                WHERE m.setor_id = ? 
                ORDER BY m.nome
            """, (setor_id,))
        
        for membro in cursor.fetchall():
            # Verificar se tem ponto aberto
            tem_ponto_aberto = self.verificar_ponto_aberto(membro['id'])
            
            # Adicionar bolinha verde se tiver ponto aberto
            if tem_ponto_aberto:
                item_text = f"● {membro['id']} - {membro['nome']} ({membro['setor']})"
            else:
                item_text = f"{membro['id']} - {membro['nome']} ({membro['setor']})"
            
            item = QListWidgetItem(item_text)
            
            # Definir cor verde para o item se tiver ponto aberto
            if tem_ponto_aberto:
                item.setForeground(Qt.GlobalColor.green)
            
            self.lista_membros.addItem(item)
        
        conn.close()

    def membro_selecionado(self):
        item = self.lista_membros.currentItem()
        if not item:
            QMessageBox.warning(self, "Erro", "Selecione um membro!")
            return None
        
        # Extrair o ID do texto (removendo a bolinha se existir)
        text = item.text()
        if text.startswith("●"):
            text = text.split(" ", 1)[1]  # Remove a bolinha e o espaço
        
        return int(text.split(" - ")[0])

    def registrar_entrada(self):
        membro_id = self.membro_selecionado()
        if not membro_id:
            return
            
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Verificar se já existe entrada aberta para este membro
        cursor.execute("SELECT id FROM registros WHERE membro_id=? AND saida IS NULL", (membro_id,))
        if cursor.fetchone():
            QMessageBox.warning(self, "Erro", "Já existe uma entrada registrada sem saída para este membro!")
            conn.close()
            return
            
        agora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cursor.execute("INSERT INTO registros (membro_id, entrada) VALUES (?, ?)", (membro_id, agora))
        conn.commit()
        conn.close()
        
        QMessageBox.information(self, "Sucesso", "Entrada registrada!")
        self.atualizar_lista()  # Atualizar a lista para mostrar a bolinha

    def registrar_saida(self):
        membro_id = self.membro_selecionado()
        if not membro_id:
            return
            
        conn = get_db_connection()
        cursor = conn.cursor()
        
        agora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cursor.execute("SELECT id FROM registros WHERE membro_id=? AND saida IS NULL ORDER BY id DESC LIMIT 1", (membro_id,))
        registro = cursor.fetchone()
        
        if registro:
            cursor.execute("UPDATE registros SET saida=? WHERE id=?", (agora, registro["id"]))
            conn.commit()
            QMessageBox.information(self, "Sucesso", "Saída registrada!")
        else:
            QMessageBox.warning(self, "Erro", "Nenhuma entrada aberta encontrada!")
        
        conn.close()
        self.atualizar_lista()  # Atualizar a lista para remover a bolinha


class TelaAdmin(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout()
        layout.addWidget(QLabel("⚙️ Administração de Membros"))
        
        # Grupo para gerenciamento de membros
        grupo_membros = QGroupBox("Gerenciar Membros")
        layout_membros = QVBoxLayout()
        
        self.lista = QListWidget()
        self.atualizar_lista()
        layout_membros.addWidget(self.lista)

        botoes = QHBoxLayout()
        btn_add = QPushButton("Adicionar")
        btn_editar = QPushButton("Editar")
        btn_del = QPushButton("Remover")
        btn_add.clicked.connect(self.adicionar)
        btn_editar.clicked.connect(self.editar)
        btn_del.clicked.connect(self.remover)
        botoes.addWidget(btn_add)
        botoes.addWidget(btn_editar)
        botoes.addWidget(btn_del)

        layout_membros.addLayout(botoes)
        grupo_membros.setLayout(layout_membros)
        layout.addWidget(grupo_membros)
        
        # Grupo para gerenciamento de setores
        grupo_setores = QGroupBox("Gerenciar Setores")
        layout_setores = QVBoxLayout()
        
        self.lista_setores = QListWidget()
        self.atualizar_lista_setores()
        layout_setores.addWidget(self.lista_setores)

        botoes_setores = QHBoxLayout()
        btn_add_setor = QPushButton("Adicionar Setor")
        btn_editar_setor = QPushButton("Editar Setor")
        btn_del_setor = QPushButton("Remover Setor")
        btn_add_setor.clicked.connect(self.adicionar_setor)
        btn_editar_setor.clicked.connect(self.editar_setor)
        btn_del_setor.clicked.connect(self.remover_setor)
        botoes_setores.addWidget(btn_add_setor)
        botoes_setores.addWidget(btn_editar_setor)
        botoes_setores.addWidget(btn_del_setor)

        layout_setores.addLayout(botoes_setores)
        grupo_setores.setLayout(layout_setores)
        layout.addWidget(grupo_setores)
        
        # Grupo para alterar senha
        grupo_senha = QGroupBox("Alterar Senha de Administrador")
        layout_senha = QFormLayout()
        
        self.senha_atual = QLineEdit()
        self.senha_atual.setEchoMode(QLineEdit.EchoMode.Password)
        self.nova_senha = QLineEdit()
        self.nova_senha.setEchoMode(QLineEdit.EchoMode.Password)
        self.confirmar_senha = QLineEdit()
        self.confirmar_senha.setEchoMode(QLineEdit.EchoMode.Password)
        
        layout_senha.addRow("Senha atual:", self.senha_atual)
        layout_senha.addRow("Nova senha:", self.nova_senha)
        layout_senha.addRow("Confirmar senha:", self.confirmar_senha)
        
        btn_alterar_senha = QPushButton("Alterar Senha")
        btn_alterar_senha.clicked.connect(self.alterar_senha)
        layout_senha.addRow(btn_alterar_senha)
        
        grupo_senha.setLayout(layout_senha)
        layout.addWidget(grupo_senha)
        
        self.setLayout(layout)

    def atualizar_lista(self):
        self.lista.clear()
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT m.id, m.nome, s.nome as setor 
            FROM membros m 
            LEFT JOIN setores s ON m.setor_id = s.id 
            ORDER BY m.nome
        """)
        for m in cursor.fetchall():
            self.lista.addItem(f"{m['id']} - {m['nome']} ({m['setor']})")
        conn.close()

    def atualizar_lista_setores(self):
        self.lista_setores.clear()
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id, nome FROM setores ORDER BY nome")
        for s in cursor.fetchall():
            self.lista_setores.addItem(f"{s['id']} - {s['nome']}")
        conn.close()

    def adicionar(self):
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Obter setores para o combobox
        cursor.execute("SELECT id, nome FROM setores ORDER BY nome")
        setores = cursor.fetchall()
        
        if not setores:
            QMessageBox.warning(self, "Erro", "Não há setores cadastrados. Adicione um setor primeiro.")
            conn.close()
            return
            
        conn.close()
        
        nome, ok = QInputDialog.getText(self, "Adicionar Membro", "Nome:")
        if ok and nome:
            # Diálogo para selecionar setor
            setores_lista = [s["nome"] for s in setores]
            setor_selecionado, ok_setor = QInputDialog.getItem(
                self, "Selecionar Setor", "Setor:", setores_lista, 0, False
            )
            
            if ok_setor and setor_selecionado:
                setor_id = next(s["id"] for s in setores if s["nome"] == setor_selecionado)
                
                conn = get_db_connection()
                cursor = conn.cursor()
                cursor.execute("INSERT INTO membros (nome, setor_id) VALUES (?, ?)", (nome, setor_id))
                conn.commit()
                conn.close()
                
                self.atualizar_lista()

    def editar(self):
        item = self.lista.currentItem()
        if not item:
            QMessageBox.warning(self, "Erro", "Selecione um membro para editar!")
            return
            
        membro_id = int(item.text().split(" - ")[0])
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Obter dados atuais do membro
        cursor.execute("SELECT nome, setor_id FROM membros WHERE id=?", (membro_id,))
        membro = cursor.fetchone()
        
        # Obter setores
        cursor.execute("SELECT id, nome FROM setores ORDER BY nome")
        setores = cursor.fetchall()
        
        conn.close()
        
        # Diálogo para editar nome
        novo_nome, ok_nome = QInputDialog.getText(
            self, "Editar Membro", "Nome:", text=membro["nome"]
        )
        
        if ok_nome and novo_nome:
            # Encontrar setor atual
            setor_atual = next((s for s in setores if s["id"] == membro["setor_id"]), None)
            setor_atual_nome = setor_atual["nome"] if setor_atual else ""
            
            # Diálogo para selecionar setor
            setores_lista = [s["nome"] for s in setores]
            setor_selecionado, ok_setor = QInputDialog.getItem(
                self, "Selecionar Setor", "Setor:", setores_lista, 
                setores_lista.index(setor_atual_nome) if setor_atual_nome in setores_lista else 0, 
                False
            )
            
            if ok_setor and setor_selecionado:
                setor_id = next(s["id"] for s in setores if s["nome"] == setor_selecionado)
                
                conn = get_db_connection()
                cursor = conn.cursor()
                cursor.execute(
                    "UPDATE membros SET nome=?, setor_id=? WHERE id=?", 
                    (novo_nome, setor_id, membro_id)
                )
                conn.commit()
                conn.close()
                
                self.atualizar_lista()

    def remover(self):
        item = self.lista.currentItem()
        if not item:
            return
            
        membro_id = int(item.text().split(" - ")[0])
        
        resposta = QMessageBox.question(
            self, "Confirmar", 
            "Tem certeza que deseja remover este membro? Todos os registros associados também serão removidos.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        
        if resposta == QMessageBox.StandardButton.Yes:
            conn = get_db_connection()
            cursor = conn.cursor()
            
            # Remover registros do membro
            cursor.execute("DELETE FROM registros WHERE membro_id=?", (membro_id,))
            # Remover o membro
            cursor.execute("DELETE FROM membros WHERE id=?", (membro_id,))
            
            conn.commit()
            conn.close()
            
            self.atualizar_lista()

    def adicionar_setor(self):
        nome, ok = QInputDialog.getText(self, "Adicionar Setor", "Nome do setor:")
        if ok and nome:
            conn = get_db_connection()
            cursor = conn.cursor()
            try:
                cursor.execute("INSERT INTO setores (nome) VALUES (?)", (nome,))
                conn.commit()
                self.atualizar_lista_setores()
            except sqlite3.IntegrityError:
                QMessageBox.warning(self, "Erro", "Já existe um setor com este nome!")
            finally:
                conn.close()

    def editar_setor(self):
        item = self.lista_setores.currentItem()
        if not item:
            QMessageBox.warning(self, "Erro", "Selecione um setor para editar!")
            return
            
        setor_id = int(item.text().split(" - ")[0])
        nome_atual = item.text().split(" - ")[1]
        
        novo_nome, ok = QInputDialog.getText(
            self, "Editar Setor", "Nome do setor:", text=nome_atual
        )
        
        if ok and novo_nome:
            conn = get_db_connection()
            cursor = conn.cursor()
            try:
                cursor.execute("UPDATE setores SET nome=? WHERE id=?", (novo_nome, setor_id))
                conn.commit()
                self.atualizar_lista_setores()
                self.atualizar_lista()  # Atualizar também a lista de membros
            except sqlite3.IntegrityError:
                QMessageBox.warning(self, "Erro", "Já existe um setor com este nome!")
            finally:
                conn.close()

    def remover_setor(self):
        item = self.lista_setores.currentItem()
        if not item:
            return
            
        setor_id = int(item.text().split(" - ")[0])
        
        # Verificar se há membros usando este setor
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) as count FROM membros WHERE setor_id=?", (setor_id,))
        count = cursor.fetchone()["count"]
        conn.close()
        
        if count > 0:
            QMessageBox.warning(
                self, "Erro", 
                f"Não é possível remover este setor pois existem {count} membros associados a ele."
            )
            return
            
        resposta = QMessageBox.question(
            self, "Confirmar", 
            "Tem certeza que deseja remover este setor?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        
        if resposta == QMessageBox.StandardButton.Yes:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("DELETE FROM setores WHERE id=?", (setor_id,))
            conn.commit()
            conn.close()
            
            self.atualizar_lista_setores()

    def alterar_senha(self):
        senha_atual = self.senha_atual.text()
        nova_senha = self.nova_senha.text()
        confirmar_senha = self.confirmar_senha.text()
        
        if not senha_atual or not nova_senha or not confirmar_senha:
            QMessageBox.warning(self, "Erro", "Todos os campos devem ser preenchidos!")
            return
            
        if nova_senha != confirmar_senha:
            QMessageBox.warning(self, "Erro", "A nova senha e a confirmação não coincidem!")
            return
            
        # Verificar senha atual
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT valor FROM config WHERE chave = 'senha_admin'")
        senha_hash_atual = cursor.fetchone()["valor"]
        
        if hashlib.sha256(senha_atual.encode()).hexdigest() != senha_hash_atual:
            QMessageBox.warning(self, "Erro", "Senha atual incorreta!")
            conn.close()
            return
            
        # Atualizar senha
        nova_senha_hash = hashlib.sha256(nova_senha.encode()).hexdigest()
        cursor.execute("UPDATE config SET valor=? WHERE chave='senha_admin'", (nova_senha_hash,))
        conn.commit()
        conn.close()
        
        QMessageBox.information(self, "Sucesso", "Senha alterada com sucesso!")
        
        # Limpar campos
        self.senha_atual.clear()
        self.nova_senha.clear()
        self.confirmar_senha.clear()


class TelaRelatorio(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout()
        layout.addWidget(QLabel("📊 Relatórios"))
        
        # Filtros
        filtro_layout = QHBoxLayout()
        filtro_layout.addWidget(QLabel("Filtrar por:"))
        
        self.filtro_tipo = QComboBox()
        self.filtro_tipo.addItems(["Todos", "Último mês", "Membro específico"])
        self.filtro_tipo.currentIndexChanged.connect(self.atualizar_filtros)
        filtro_layout.addWidget(self.filtro_tipo)
        
        self.filtro_membro = QComboBox()
        self.filtro_membro.setVisible(False)
        filtro_layout.addWidget(self.filtro_membro)
        
        btn_gerar = QPushButton("Gerar Relatório")
        btn_gerar.clicked.connect(self.gerar_relatorio)
        filtro_layout.addWidget(btn_gerar)
        
        filtro_layout.addStretch()
        layout.addLayout(filtro_layout)

        self.tabela = QTableWidget()
        layout.addWidget(self.tabela)
        
        # Estatísticas
        self.lbl_estatisticas = QLabel()
        layout.addWidget(self.lbl_estatisticas)

        btn_export = QPushButton("Exportar TXT")
        btn_export.clicked.connect(self.exportar)
        layout.addWidget(btn_export)

        self.setLayout(layout)
        self.carregar_membros()
        
    def carregar_membros(self):
        """Carrega a lista de membros para o combobox"""
        self.filtro_membro.clear()
        
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT m.id, m.nome, s.nome as setor 
            FROM membros m 
            LEFT JOIN setores s ON m.setor_id = s.id 
            ORDER BY m.nome
        """)
        
        for membro in cursor.fetchall():
            self.filtro_membro.addItem(f"{membro['nome']} ({membro['setor']})", membro['id'])
        
        conn.close()
        
    def atualizar_filtros(self):
        """Mostra/oculta filtros com base no tipo selecionado"""
        if self.filtro_tipo.currentText() == "Membro específico":
            self.filtro_membro.setVisible(True)
        else:
            self.filtro_membro.setVisible(False)
            
    def calcular_horas(self, entrada, saida):
        """Calcula horas trabalhadas entre dois horários"""
        if not entrada or not saida:
            return "0:00"
            
        fmt = "%Y-%m-%d %H:%M:%S"
        dt_entrada = datetime.strptime(entrada, fmt)
        dt_saida = datetime.strptime(saida, fmt)
        
        diferenca = dt_saida - dt_entrada
        horas = diferenca.total_seconds() / 3600
        
        horas_int = int(horas)
        minutos_int = int((horas - horas_int) * 60)
        
        return f"{horas_int}:{minutos_int:02d}"
        
    def gerar_relatorio(self):
        """Gera o relatório com base nos filtros selecionados"""
        filtro = self.filtro_tipo.currentText()
        membro_id = self.filtro_membro.currentData() if self.filtro_membro.isVisible() else None
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Construir query base
        query = """
            SELECT m.nome as membro, s.nome as setor, r.entrada, r.saida,
                   (julianday(r.saida) - julianday(r.entrada)) * 24 as horas
            FROM registros r
            JOIN membros m ON m.id = r.membro_id
            LEFT JOIN setores s ON m.setor_id = s.id
            WHERE r.saida IS NOT NULL
        """
        
        params = []
        
        # Aplicar filtros
        if filtro == "Último mês":
            um_mes_atras = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
            query += " AND date(r.entrada) >= ?"
            params.append(um_mes_atras)
        elif filtro == "Membro específico" and membro_id:
            query += " AND m.id = ?"
            params.append(membro_id)
            
        query += " ORDER BY r.entrada DESC"
        
        cursor.execute(query, params)
        dados = cursor.fetchall()
        
        # Calcular totais
        total_horas = 0
        horas_por_membro = {}
        
        for registro in dados:
            horas = registro["horas"] or 0
            total_horas += horas
            
            membro = registro["membro"]
            if membro not in horas_por_membro:
                horas_por_membro[membro] = 0
            horas_por_membro[membro] += horas
        
        # Configurar tabela
        self.tabela.setRowCount(len(dados))
        self.tabela.setColumnCount(5)
        self.tabela.setHorizontalHeaderLabels(["Membro", "Setor", "Entrada", "Saída", "Horas"])
        
        for i, row in enumerate(dados):
            self.tabela.setItem(i, 0, QTableWidgetItem(row["membro"]))
            self.tabela.setItem(i, 1, QTableWidgetItem(row["setor"] or ""))
            self.tabela.setItem(i, 2, QTableWidgetItem(row["entrada"]))
            self.tabela.setItem(i, 3, QTableWidgetItem(row["saida"]))
            
            # Calcular horas formatadas
            horas_formatadas = self.calcular_horas(row["entrada"], row["saida"])
            self.tabela.setItem(i, 4, QTableWidgetItem(horas_formatadas))
        
        # Ajustar tamanho das colunas
        self.tabela.resizeColumnsToContents()
        
        # Exibir estatísticas
        estatisticas = f"Total de registros: {len(dados)} | Total de horas: {total_horas:.2f}\n"
        estatisticas += "Horas por membro:\n"
        
        for membro, horas in horas_por_membro.items():
            horas_int = int(horas)
            minutos_int = int((horas - horas_int) * 60)
            estatisticas += f"  {membro}: {horas_int}:{minutos_int:02d}\n"
        
        self.lbl_estatisticas.setText(estatisticas)
        conn.close()

    def exportar(self):
        """Exporta o relatório para arquivo TXT"""
        if self.tabela.rowCount() == 0:
            QMessageBox.warning(self, "Erro", "Não há dados para exportar!")
            return
            
        try:
            with open("relatorio.txt", "w", encoding="utf-8") as f:
                # Escrever cabeçalho
                f.write("Relatório de Pontos - " + datetime.now().strftime("%d/%m/%Y %H:%M") + "\n")
                f.write("=" * 50 + "\n\n")
                
                # Escrever dados da tabela
                headers = []
                for col in range(self.tabela.columnCount()):
                    headers.append(self.tabela.horizontalHeaderItem(col).text())
                
                f.write("\t".join(headers) + "\n")
                
                for i in range(self.tabela.rowCount()):
                    linha = []
                    for j in range(self.tabela.columnCount()):
                        item = self.tabela.item(i, j)
                        linha.append(item.text() if item else "")
                    f.write("\t".join(linha) + "\n")
                
                # Escrever estatísticas
                f.write("\n" + "=" * 50 + "\n")
                f.write(self.lbl_estatisticas.text())
                
            QMessageBox.information(self, "Sucesso", "Relatório exportado como relatorio.txt")
        except Exception as e:
            QMessageBox.critical(self, "Erro", f"Erro ao exportar relatório: {str(e)}")


# ================= MAIN WINDOW =================
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Sistema de Ponto - DAE")
        self.setGeometry(200, 200, 1200, 700)

        # Define ícone da janela
        self.setWindowIcon(QIcon("icone.ico"))

        # MENU LATERAL
        self.menu = QListWidget()
        self.menu.addItem("Registro de Ponto")
        self.menu.addItem("Administração")
        self.menu.addItem("Relatórios")
        self.menu.setFixedWidth(200)
        self.menu.currentRowChanged.connect(self.trocar_tela)

        # ÁREA DE TELAS
        self.tela_ponto = TelaPonto()
        self.tela_admin = TelaAdmin()
        self.tela_relatorio = TelaRelatorio()

        self.stacked = QStackedWidget()
        self.stacked.addWidget(self.tela_ponto)      # index 0
        self.stacked.addWidget(self.tela_admin)      # index 1
        self.stacked.addWidget(self.tela_relatorio)  # index 2

        # LAYOUT PRINCIPAL
        central = QWidget()
        layout = QHBoxLayout()
        layout.addWidget(self.menu)
        layout.addWidget(self.stacked, 1)
        central.setLayout(layout)
        self.setCentralWidget(central)
        
        # Conectar evento de fechamento
        app.aboutToQuit.connect(self.fechar_aplicacao)

    def trocar_tela(self, index):
        if index in [1, 2]:  # protege Admin e Relatórios
            # Verificar senha
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT valor FROM config WHERE chave = 'senha_admin'")
            senha_hash = cursor.fetchone()["valor"]
            conn.close()
            
            senha, ok = QInputDialog.getText(
                self, "Senha", "Digite a senha:", QLineEdit.EchoMode.Password
            )
            
            if not ok or hashlib.sha256(senha.encode()).hexdigest() != senha_hash:
                QMessageBox.warning(self, "Erro", "Senha incorreta!")
                self.menu.setCurrentRow(0)
                return
                
            if index == 2:
                self.tela_relatorio.carregar_membros()
                self.tela_relatorio.gerar_relatorio()
                
        self.stacked.setCurrentIndex(index)
        
    def fechar_aplicacao(self):
        """Fecha qualquer conexão com o banco ao sair"""
        # Como estamos usando get_db_connection() que cria uma nova conexão a cada vez,
        # não precisamos fechar uma conexão global aqui


# ================= EXECUTAR =================
if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = MainWindow()
    win.show()
    app.exec()