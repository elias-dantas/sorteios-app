// ============================================================
//  RIFA — lógica de frontend
//  Vinculação dupla (id + globais) imune a cache/HTML antigo,
//  atualizações otimistas com rollback e desfazer.
// ============================================================
(function () {
    'use strict';

    var rifaAtiva = null;
    var historicoRifas = [];
    var compradoresCache = {};
    var filtroRifa = 'todos';
    var visaoRifa = 'admin';
    var ordemRifa = 'asc';
    var numeroSelecionado = null;
    var numeroDetalhe = null;
    var adminAutenticado = false;

    var moedaBR = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' });

    function $(id) { return document.getElementById(id); }
    function clone(o) { return JSON.parse(JSON.stringify(o)); }

    function formatarDataISO(iso) {
        if (!iso) return '--';
        if (iso.indexOf('/') >= 0) return iso;
        var p = iso.split('-');
        return (p.length === 3) ? p[2] + '/' + p[1] + '/' + p[0] : iso;
    }

    function dataFutura(dias) {
        var d = new Date();
        d.setDate(d.getDate() + dias);
        return d.toISOString().slice(0, 10);
    }

    function ehDemo(r) { return !!r && typeof r.nome === 'string' && r.nome.indexOf('Demo:') === 0; }

    // ---------- Toast com ação (desfazer) ----------
    function mostrarToast(msg, tipo, rotuloAcao, fnAcao) {
        var t = $('rifaToast');
        if (!t) {
            t = document.createElement('div');
            t.id = 'rifaToast';
            t.className = 'rifa-toast';
            document.body.appendChild(t);
        }
        t.innerHTML = '';
        t.appendChild(document.createTextNode(msg));
        if (rotuloAcao && fnAcao) {
            var b = document.createElement('button');
            b.type = 'button';
            b.textContent = rotuloAcao;
            b.style.cssText = 'margin-left:12px;padding:5px 12px;border:none;border-radius:8px;background:var(--accent-gradient);color:#fff;font-weight:700;cursor:pointer;';
            b.addEventListener('click', function () {
                t.classList.remove('visivel');
                fnAcao();
            });
            t.appendChild(b);
        }
        t.className = 'rifa-toast visivel ' + (tipo || '');
        clearTimeout(t._timer);
        t._timer = setTimeout(function () { t.classList.remove('visivel'); }, rotuloAcao ? 7000 : 3200);
    }

    function apiRifa(url, metodo, corpo) {
        var opts = { method: metodo || 'GET', headers: { 'Content-Type': 'application/json' } };
        if (corpo) opts.body = JSON.stringify(corpo);
        return fetch(url, opts).then(function (r) {
            if (r.status === 401) {
                window.location.href = '/admin/login?proxima=' + encodeURIComponent(window.location.href);
                return { erro: 'Autenticação necessária' };
            }
            return r.json();
        });
    }

    // ---------- Autenticação ----------
    function verificarAutenticacao() {
        return fetch('/rifa/auth/status').then(function (r) { return r.json(); }).then(function (data) {
            adminAutenticado = !!data.autenticado;
            aplicarVisao();
        }).catch(function () {
            adminAutenticado = false;
            aplicarVisao();
        });
    }

    // ---------- Modais ----------
    function abrirModal(id) {
        var m = $(id);
        if (!m) return;
        m.classList.add('aberto');
        m.style.display = 'flex';
        document.body.style.overflow = 'hidden';
    }

    function fecharModal(id) {
        var m = $(id);
        if (!m) return;
        m.classList.remove('aberto');
        m.style.display = '';
        if (!document.querySelector('.modal-rifa.aberto')) document.body.style.overflow = '';
    }

    function abrirModalNovaRifa() { abrirModal('modalNovaRifa'); }
    function abrirModalCadastrarComprador() { abrirModal('modalCadastrarComprador'); }

    // ---------- Estado ----------
    function carregarRifa() {
        return apiRifa('/rifa/estado').then(function (data) {
            rifaAtiva = data.rifa_ativa || null;
            historicoRifas = data.historico || [];
            compradoresCache = rifaAtiva ? (rifaAtiva.compradores || {}) : {};
            renderRifa();
        }).catch(function (e) {
            mostrarToast('Erro ao carregar rifa: ' + e.message, 'erro');
        });
    }

    function renderRifa() {
        var sem = $('rifa-sem-ativa'), com = $('rifa-com-ativa'), hist = $('rifaHistorico');
        var chip = $('demoChip');
        if (chip) chip.style.display = (adminAutenticado && ehDemo(rifaAtiva)) ? 'block' : 'none';

        if (!rifaAtiva) {
            if (sem) sem.style.display = 'block';
            if (com) com.style.display = 'none';
        } else {
            if (sem) sem.style.display = 'none';
            if (com) com.style.display = 'block';
            $('rifaNome').textContent = rifaAtiva.nome;
            $('rifaDescricao').textContent = rifaAtiva.descricao || 'Sem descrição';
            $('rifaDataCriacao').textContent = formatarDataISO(rifaAtiva.data_criacao);
            $('rifaDataFim').textContent = formatarDataISO(rifaAtiva.data_fim_vendas);
            $('rifaDataSorteio').textContent = formatarDataISO(rifaAtiva.data_sorteio);
            var dest = $('rifaDataSorteioDestaque');
            if (dest) dest.textContent = formatarDataISO(rifaAtiva.data_sorteio);
            renderFinanceiro();
            renderGrid();
            atualizarContador();
            preencherSelectCompradores();
            if (rifaAtiva.vencedor) exibirVencedor(rifaAtiva.vencedor);
            else { var r = $('resultadoSorteioRifa'); if (r) r.style.display = 'none'; }
        }
        renderHistorico();
        if (hist) hist.style.display = historicoRifas.length ? 'block' : 'none';
        aplicarVisao();
    }

    function renderFinanceiro() {
        var vendidos = Object.keys(rifaAtiva.numeros || {}).length;
        var arrecadado = vendidos * (rifaAtiva.preco_unitario || 0);
        var custo = rifaAtiva.custo_item || 0;
        var saldo = arrecadado - custo;
        $('valorCustoItem').textContent = moedaBR.format(custo);
        $('valorArrecadado').textContent = moedaBR.format(arrecadado);
        var el = $('valorSaldo');
        el.textContent = moedaBR.format(saldo);
        el.className = 'financeiro-valor ' + (saldo >= 0 ? 'positivo' : 'negativo');
        var alerta = $('alertaFinanceiro'), msg = $('mensagemAlertaFinanceiro');
        alerta.style.display = 'block';
        if (saldo < 0) {
            alerta.classList.remove('ok');
            msg.textContent = 'Faltam ' + moedaBR.format(Math.abs(saldo)) + ' para cobrir o custo do item.';
        } else {
            alerta.classList.add('ok');
            msg.textContent = 'Meta atingida! Lucro atual de ' + moedaBR.format(saldo) + '.';
        }
    }

    function listaOrdenada() {
        var nums = [];
        for (var n = rifaAtiva.minimo; n <= rifaAtiva.maximo; n++) nums.push(n);
        var vend = rifaAtiva.numeros || {};
        if (ordemRifa === 'desc') nums.reverse();
        if (ordemRifa === 'vendidos') {
            nums.sort(function (a, b) {
                var va = vend[String(a)] ? 0 : 1, vb = vend[String(b)] ? 0 : 1;
                return va - vb || a - b;
            });
        }
        return nums;
    }

    function renderGrid() {
        var grid = $('rifaGrid');
        if (!grid || !rifaAtiva) return;
        grid.innerHTML = '';
        var frag = document.createDocumentFragment();
        var vend = rifaAtiva.numeros || {};
        var venc = rifaAtiva.vencedor ? String(rifaAtiva.vencedor.numero) : null;
        listaOrdenada().forEach(function (n) {
            var cell = document.createElement('div');
            cell.className = 'rifa-numero';
            cell.dataset.numero = n;
            cell.tabIndex = 0;
            cell.textContent = n;
            if (vend[String(n)]) {
                cell.classList.add('vendido');
                var cid = vend[String(n)].comprador_id;
                cell.title = 'Vendido para: ' + (cid && compradoresCache[cid] ? compradoresCache[cid].nome : 'Sem comprador') + ' (clique para detalhes)';
            } else {
                cell.title = 'Disponível (clique para vender)';
            }
            if (venc === String(n)) cell.classList.add('vencedor');
            frag.appendChild(cell);
        });
        grid.appendChild(frag);
        aplicarFiltro();
    }

    function aplicarFiltro() {
        var grid = $('rifaGrid');
        if (!grid || !rifaAtiva) return;
        var vend = rifaAtiva.numeros || {};
        grid.querySelectorAll('.rifa-numero').forEach(function (c) {
            var v = !!vend[c.dataset.numero];
            var oculto = false;
            if (filtroRifa === 'disponiveis') oculto = v;
            if (filtroRifa === 'vendidos') oculto = !v;
            c.classList.toggle('oculto', oculto);
        });
    }

    function setFiltroRifa(f) {
        filtroRifa = f;
        document.querySelectorAll('.btn-filtro').forEach(function (b) {
            b.classList.toggle('active', b.dataset.filtro === f);
        });
        aplicarFiltro();
    }

    function filtrarNumeros() {
        var el = $('buscaNumero');
        if (!el || !rifaAtiva) return;
        var n = parseInt(el.value.trim(), 10);
        if (isNaN(n) || n < rifaAtiva.minimo || n > rifaAtiva.maximo) return;
        var cell = document.querySelector('.rifa-numero[data-numero="' + n + '"]');
        if (cell) {
            cell.classList.remove('oculto');
            cell.scrollIntoView({ behavior: 'smooth', block: 'center' });
            cell.classList.add('destaque');
            setTimeout(function () { cell.classList.remove('destaque'); }, 1400);
        }
    }

    function atualizarContador() {
        var total = rifaAtiva.maximo - rifaAtiva.minimo + 1;
        var vend = Object.keys(rifaAtiva.numeros || {}).length;
        var comp = Object.keys(rifaAtiva.compradores || {}).length;
        $('contadorVendidos').textContent = vend + '/' + total + ' vendidos';
        $('contadorCompradores').textContent = comp + ' compradores';
    }

    // ---------- Visões ----------
    function mudarVisaoRifa(v) {
        if (!adminAutenticado) return; // somente-leitura para não autenticados
        visaoRifa = v;
        var a = $('btnVisaoAdmin'), s = $('btnVisaoSorteio');
        if (a) a.classList.toggle('active', v === 'admin');
        if (s) s.classList.toggle('active', v === 'sorteio');
        aplicarVisao();
    }

    function aplicarVisao() {
        var aut = adminAutenticado;

        // Sem login: força visão de sorteio e oculta o toggle
        if (!aut) {
            visaoRifa = 'sorteio';
        }
        var admin = (visaoRifa === 'admin') && aut;

        // Toggle de visão
        var tw = $('rifaToggleWrap');
        if (tw) tw.style.display = aut ? 'block' : 'none';

        // Banner de login (topo, ambos os estados)
        var bt = $('bannerLoginTopo');
        if (bt) bt.style.display = aut ? 'none' : 'block';

        // Estados vazios
        var ea = $('emptyAdmin'), es = $('emptySorteio');
        if (ea) ea.style.display = admin ? 'block' : 'none';
        if (es) es.style.display = admin ? 'none' : 'block';

        // Botões administrativos do estado vazio
        var bce = $('btnCriarRifaEmpty');
        if (bce) bce.style.display = aut ? 'inline-block' : 'none';
        var bva = $('btnVoltarAdmin');
        if (bva) bva.style.display = aut ? 'inline-block' : 'none';

        // Painel financeiro / toolbar / contador
        var fin = $('painelFinanceiro'), al = $('alertaFinanceiro');
        var tb = document.querySelector('.rifa-toolbar'), bc = $('btnCadastrarComprador');
        var chip = $('demoChip'), cartao = $('cartaoDataSorteio');
        var be = $('btnEditarRifa'), bx = $('btnExcluirRifa'), bn = $('btnNovaRifaHeader'), bc2 = $('btnEncerrarRifa');
        if (fin) fin.style.display = admin ? 'grid' : 'none';
        if (al) al.style.display = admin ? 'block' : 'none';
        if (tb) tb.style.display = admin ? 'flex' : 'none';
        if (bc) bc.style.display = admin ? 'inline-block' : 'none';
        if (chip) chip.style.display = (admin && ehDemo(rifaAtiva)) ? 'block' : 'none';
        if (cartao) cartao.style.display = (!admin && rifaAtiva) ? 'flex' : 'none';
        if (be) be.style.display = admin ? 'inline-block' : 'none';
        if (bx) bx.style.display = admin ? 'inline-block' : 'none';
        if (bn) bn.style.display = admin ? 'inline-block' : 'none';
        if (bc2) bc2.style.display = admin ? 'inline-block' : 'none';

        // Oculta TODOS os botões administrativos quando não autenticado
        var botoesAcao = document.querySelectorAll('.rifa-acoes-header .btn-rifa-acao, .rifa-acoes-footer .btn-rifa-acao');
        botoesAcao.forEach(function (btn) {
            btn.style.display = aut ? '' : 'none';
        });
    }

    // ---------- Criar ----------
    function criarNovaRifa() {
        var corpo = {
            nome: $('novaRifaNome').value,
            descricao: $('novaRifaDescricao').value,
            custo_item: parseFloat($('novaRifaCusto').value) || 0,
            preco_unitario: parseFloat($('novaRifaPreco').value) || 0,
            minimo: parseInt($('novaRifaMin').value, 10) || 1,
            maximo: parseInt($('novaRifaMax').value, 10) || 100,
            data_fim_vendas: $('novaRifaDataFim').value,
            data_sorteio: $('novaRifaDataSorteio').value
        };
        return apiRifa('/rifa/criar', 'POST', corpo).then(function (data) {
            if (data.erro) { mostrarToast(data.erro, 'erro'); return; }
            fecharModal('modalNovaRifa');
            mostrarToast('Rifa criada com sucesso!', 'ok');
            return carregarRifa().then(purgarDemoDoHistorico);
        });
    }

    function purgarDemoDoHistorico() {
        var demos = historicoRifas.filter(ehDemo);
        if (!demos.length) return Promise.resolve();
        return Promise.all(demos.map(function (d) {
            return apiRifa('/rifa/excluir-historico/' + d.id, 'DELETE');
        })).then(carregarRifa);
    }

    // ---------- Editar ----------
    function abrirModalEditar() {
        if (!rifaAtiva) { mostrarToast('Nenhuma rifa ativa para editar.', 'erro'); return; }
        $('editNome').value = rifaAtiva.nome || '';
        $('editDescricao').value = rifaAtiva.descricao || '';
        $('editCusto').value = rifaAtiva.custo_item != null ? rifaAtiva.custo_item : 0;
        $('editPreco').value = rifaAtiva.preco_unitario != null ? rifaAtiva.preco_unitario : 0;
        $('editMin').value = rifaAtiva.minimo;
        $('editMax').value = rifaAtiva.maximo;
        $('editDataFim').value = rifaAtiva.data_fim_vendas || '';
        $('editDataSorteio').value = rifaAtiva.data_sorteio || '';
        var temVendas = Object.keys(rifaAtiva.numeros || {}).length > 0;
        $('editMin').disabled = temVendas;
        $('editMax').disabled = temVendas;
        $('notaEditRange').style.display = temVendas ? 'block' : 'none';
        abrirModal('modalEditarRifa');
    }

    function salvarEdicao() {
        if (!rifaAtiva) return Promise.resolve();
        var snapshot = clone(rifaAtiva);
        var temVendas = Object.keys(rifaAtiva.numeros || {}).length > 0;
        var corpo = {
            nome: $('editNome').value,
            descricao: $('editDescricao').value,
            custo_item: parseFloat($('editCusto').value) || 0,
            preco_unitario: parseFloat($('editPreco').value) || 0,
            minimo: temVendas ? rifaAtiva.minimo : (parseInt($('editMin').value, 10) || rifaAtiva.minimo),
            maximo: temVendas ? rifaAtiva.maximo : (parseInt($('editMax').value, 10) || rifaAtiva.maximo),
            data_fim_vendas: $('editDataFim').value,
            data_sorteio: $('editDataSorteio').value
        };
        rifaAtiva.nome = corpo.nome;
        rifaAtiva.descricao = corpo.descricao;
        rifaAtiva.custo_item = corpo.custo_item;
        rifaAtiva.preco_unitario = corpo.preco_unitario;
        rifaAtiva.minimo = corpo.minimo;
        rifaAtiva.maximo = corpo.maximo;
        rifaAtiva.data_fim_vendas = corpo.data_fim_vendas;
        rifaAtiva.data_sorteio = corpo.data_sorteio;
        renderRifa();
        fecharModal('modalEditarRifa');
        return apiRifa('/rifa/editar', 'POST', corpo).then(function (data) {
            if (data.erro) {
                rifaAtiva = snapshot;
                renderRifa();
                mostrarToast(data.erro, 'erro');
                return;
            }
            mostrarToast('Rifa atualizada!', 'ok');
            return carregarRifa();
        });
    }

    // ---------- Excluir ativa (com desfazer) ----------
    function excluirRifa() {
        if (!rifaAtiva) { mostrarToast('Nenhuma rifa ativa para excluir.', 'erro'); return Promise.resolve(); }
        var nome = rifaAtiva.nome;
        if (!confirm('Excluir permanentemente a rifa "' + nome + '"?\nTodas as vendas e compradores serão removidos.')) return Promise.resolve();
        var snapshot = clone(rifaAtiva);
        rifaAtiva = null;
        renderRifa();
        return apiRifa('/rifa/excluir', 'DELETE').then(function (data) {
            if (data.erro) {
                rifaAtiva = snapshot;
                renderRifa();
                mostrarToast(data.erro, 'erro');
                return;
            }
            mostrarToast('Rifa "' + nome + '" excluída.', 'ok', 'Desfazer', function () {
                apiRifa('/rifa/restaurar', 'POST', snapshot).then(function (r) {
                    if (r.erro) { mostrarToast(r.erro, 'erro'); return; }
                    mostrarToast('Rifa restaurada.', 'ok');
                    carregarRifa();
                });
            });
            return carregarRifa();
        });
    }

    // ---------- Compradores ----------
    function cadastrarComprador() {
        return apiRifa('/rifa/cadastrar-comprador', 'POST', {
            nome: $('compradorNome').value,
            telefone: $('compradorTelefone').value,
            email: $('compradorEmail').value
        }).then(function (data) {
            if (data.erro) { mostrarToast(data.erro, 'erro'); return; }
            fecharModal('modalCadastrarComprador');
            mostrarToast('Comprador ' + data.nome + ' cadastrado!', 'ok');
            return carregarRifa();
        });
    }

    function preencherSelectCompradores() {
        var sel = $('selectComprador');
        if (!sel) return;
        sel.innerHTML = '<option value="">-- Selecione um comprador --</option><option value="__novo__">➕ Cadastrar novo comprador</option>';
        Object.keys(compradoresCache).forEach(function (id) {
            var c = compradoresCache[id];
            var o = document.createElement('option');
            o.value = id;
            o.textContent = c.nome + ' — ' + c.telefone;
            sel.appendChild(o);
        });
    }

    function toggleNovoCompradorInline() {
        var novo = $('selectComprador').value === '__novo__';
        var box = $('novoCompradorInline');
        if (box) box.style.display = novo ? 'block' : 'none';
    }

    // ---------- Venda otimista ----------
    function confirmarVenda() {
        var cid = $('selectComprador').value;
        var cadeia;
        if (cid === '__novo__') {
            cadeia = apiRifa('/rifa/cadastrar-comprador', 'POST', {
                nome: $('inlineCompradorNome').value,
                telefone: $('inlineCompradorTelefone').value,
                email: $('inlineCompradorEmail').value
            }).then(function (novo) {
                if (novo.erro) { mostrarToast(novo.erro, 'erro'); return null; }
                return novo.comprador_id;
            });
        } else {
            cadeia = Promise.resolve(cid || null);
        }
        return cadeia.then(function (compradorId) {
            if (!compradorId) { if (cid !== '') mostrarToast('Selecione ou cadastre um comprador.', 'erro'); return; }
            var n = numeroSelecionado;
            rifaAtiva.numeros = rifaAtiva.numeros || {};
            rifaAtiva.numeros[String(n)] = { comprador_id: compradorId, vendido_em: new Date().toISOString() };
            renderGrid(); atualizarContador(); renderFinanceiro();
            fecharModal('modalVenderNumero');
            return apiRifa('/rifa/vender', 'POST', { numero: n, comprador_id: compradorId }).then(function (data) {
                if (data.erro) {
                    delete rifaAtiva.numeros[String(n)];
                    renderGrid(); atualizarContador(); renderFinanceiro();
                    mostrarToast(data.erro, 'erro');
                    return;
                }
                mostrarToast('Número ' + n + ' vendido!', 'ok');
                return carregarRifa();
            });
        });
    }

    // ---------- Liberação com desfazer ----------
    function liberarNumero(n, silencioso) {
        var registro = (rifaAtiva.numeros || {})[String(n)];
        if (!registro) return Promise.resolve();
        delete rifaAtiva.numeros[String(n)];
        renderGrid(); atualizarContador(); renderFinanceiro();
        return apiRifa('/rifa/liberar', 'POST', { numero: n }).then(function (data) {
            if (data.erro) {
                rifaAtiva.numeros[String(n)] = registro;
                renderGrid(); atualizarContador(); renderFinanceiro();
                mostrarToast(data.erro, 'erro');
                return;
            }
            if (!silencioso) {
                mostrarToast('Número ' + n + ' liberado.', 'ok', 'Desfazer', function () {
                    apiRifa('/rifa/vender', 'POST', { numero: n, comprador_id: registro.comprador_id || '' })
                        .then(carregarRifa);
                });
            }
            return carregarRifa();
        });
    }

    // ---------- Detalhe do número ----------
    function abrirDetalhe(n) {
        numeroDetalhe = n;
        var reg = (rifaAtiva.numeros || {})[String(n)] || {};
        var c = reg.comprador_id ? compradoresCache[reg.comprador_id] : null;
        $('detNumero').textContent = n;
        $('detNome').textContent = c ? c.nome : 'Sem comprador vinculado';
        $('detTelefone').textContent = c ? c.telefone : '--';
        $('detEmail').textContent = (c && c.email) ? c.email : 'Não informado';
        $('detData').textContent = reg.vendido_em ? new Date(reg.vendido_em).toLocaleString('pt-BR') : '--';
        abrirModal('modalDetalheNumero');
    }

    function trocarComprador() {
        var n = numeroDetalhe;
        fecharModal('modalDetalheNumero');
        return liberarNumero(n, true).then(function () {
            numeroSelecionado = n;
            $('numeroVendaTitulo').textContent = n;
            $('selectComprador').value = '';
            var box = $('novoCompradorInline');
            if (box) box.style.display = 'none';
            abrirModal('modalVenderNumero');
        });
    }

    // ---------- Sorteio ----------
    function sortearRifa() {
        if (!rifaAtiva) { mostrarToast('Nenhuma rifa ativa.', 'erro'); return Promise.resolve(); }
        var vend = Object.keys(rifaAtiva.numeros || {}).length;
        if (!vend) { mostrarToast('Nenhum número vendido para sortear.', 'erro'); return Promise.resolve(); }
        if (!confirm('Sortear o vencedor entre ' + vend + ' número(s) vendido(s)?')) return Promise.resolve();
        return apiRifa('/rifa/sortear', 'POST').then(function (data) {
            if (data.erro) { mostrarToast(data.erro, 'erro'); return; }
            exibirVencedor(data.vencedor);
            mostrarToast('Vencedor sorteado!', 'ok');
            return carregarRifa();
        });
    }

    function exibirVencedor(v) {
        var box = $('resultadoSorteioRifa');
        if (!box) return;
        box.style.display = 'block';
        $('vencedorNumero').textContent = v.numero;
        $('vencedorNome').textContent = v.nome_exibido;
        $('vencedorTelefone').textContent = v.telefone_exibido;
        var cell = document.querySelector('.rifa-numero[data-numero="' + v.numero + '"]');
        if (cell) {
            cell.classList.add('vencedor');
            cell.scrollIntoView({ behavior: 'smooth', block: 'center' });
        }
    }

    // ---------- Encerrar (com desfazer) / histórico / demo ----------
    function encerrarRifa() {
        if (!rifaAtiva) return Promise.resolve();
        if (!confirm('Encerrar a rifa ativa? Ela será movida para o histórico.')) return Promise.resolve();
        var snapshot = clone(rifaAtiva);
        return apiRifa('/rifa/encerrar', 'POST').then(function (data) {
            if (data.erro) { mostrarToast(data.erro, 'erro'); return; }
            mostrarToast('Rifa encerrada. Arrecadado: ' + moedaBR.format(data.total_arrecadado), 'ok', 'Desfazer', function () {
                apiRifa('/rifa/restaurar', 'POST', snapshot).then(function () {
                    return apiRifa('/rifa/excluir-historico/' + snapshot.id, 'DELETE');
                }).then(function () {
                    mostrarToast('Rifa reaberta.', 'ok');
                    carregarRifa();
                });
            });
            return carregarRifa();
        });
    }

    function limparDemo() {
        if (!ehDemo(rifaAtiva)) return Promise.resolve();
        var id = rifaAtiva.id;
        return apiRifa('/rifa/encerrar', 'POST').then(function () {
            return apiRifa('/rifa/excluir-historico/' + id, 'DELETE');
        }).then(function () {
            mostrarToast('Demonstração removida.', 'ok');
            return carregarRifa();
        });
    }

    function excluirDoHistorico(id) {
        var obj = null;
        for (var i = 0; i < historicoRifas.length; i++) if (historicoRifas[i].id === id) obj = historicoRifas[i];
        if (!obj) return Promise.resolve();
        if (!confirm('Excluir a rifa "' + obj.nome + '" do histórico?')) return Promise.resolve();
        var snapshot = clone(obj);
        historicoRifas = historicoRifas.filter(function (h) { return h.id !== id; });
        renderHistorico();
        var hist = $('rifaHistorico');
        if (hist) hist.style.display = historicoRifas.length ? 'block' : 'none';
        return apiRifa('/rifa/excluir-historico/' + id, 'DELETE').then(function (data) {
            if (data.erro) {
                historicoRifas.push(snapshot);
                renderHistorico();
                if (hist) hist.style.display = 'block';
                mostrarToast(data.erro, 'erro');
                return;
            }
            mostrarToast('Rifa removida do histórico.', 'ok', 'Desfazer', function () {
                apiRifa('/rifa/restaurar-historico', 'POST', snapshot).then(function () {
                    mostrarToast('Rifa restaurada no histórico.', 'ok');
                    carregarRifa();
                });
            });
        });
    }

    function renderHistorico() {
        var lista = $('listaHistorico');
        if (!lista) return;
        lista.innerHTML = '';
        historicoRifas.slice().reverse().forEach(function (r) {
            var item = document.createElement('div');
            item.className = 'historico-item';
            var venc = r.vencedor ? ('🏆 ' + r.vencedor.numero + ' — ' + r.vencedor.nome_exibido) : 'Sem sorteio registrado';
            var info = document.createElement('div');
            info.className = 'hi-info';
            var n1 = document.createElement('span'); n1.className = 'hi-nome'; n1.textContent = r.nome;
            var n2 = document.createElement('span'); n2.className = 'hi-meta';
            n2.textContent = formatarDataISO(r.data_criacao) + ' • Sorteio: ' + formatarDataISO(r.data_sorteio) +
                ' • ' + (r.total_vendidos || 0) + ' vendidos • ' + moedaBR.format(r.total_arrecadado || 0);
            var n3 = document.createElement('span'); n3.className = 'hi-vencedor'; n3.textContent = venc;
            info.appendChild(n1); info.appendChild(n2); info.appendChild(n3);
            if (adminAutenticado) {
                var btn = document.createElement('button');
                btn.className = 'btn-rifa-acao btn-danger';
                btn.type = 'button';
                btn.dataset.excluir = r.id;
                btn.textContent = '🗑️';
                item.appendChild(info); item.appendChild(btn);
            } else {
                item.appendChild(info);
            }
            lista.appendChild(item);
        });
    }

    // ---------- Imagem ----------
    function gerarImagemRifa() {
        if (!rifaAtiva) { mostrarToast('Nenhuma rifa ativa.', 'erro'); return; }
        if (window.__h2cMissing || typeof html2canvas === 'undefined') {
            mostrarToast('Biblioteca de imagem indisponível (sem conexão com o CDN).', 'erro');
            return;
        }
        mostrarToast('Gerando imagem...');
        var node = document.createElement('div');
        node.style.cssText = 'position:fixed;left:-10000px;top:0;width:1000px;padding:32px;background:#ffffff;color:#1a1a2e;font-family:Segoe UI,sans-serif;';
        var vend = rifaAtiva.numeros || {};
        var cells = '';
        for (var n = rifaAtiva.minimo; n <= rifaAtiva.maximo; n++) {
            var v = !!vend[String(n)];
            cells += '<div style="aspect-ratio:1;display:flex;align-items:center;justify-content:center;border-radius:8px;font-weight:700;font-size:14px;border:1px solid #667eea;' +
                (v ? 'background:#e2e8f0;color:#a0aec0;' : 'background:#667eea;color:#fff;') + '">' + n + '</div>';
        }
        node.innerHTML =
            '<h2 style="margin:0 0 6px;color:#667eea;">🎟️ ' + rifaAtiva.nome + '</h2>' +
            '<p style="margin:0 0 4px;color:#4a5568;">' + (rifaAtiva.descricao || '') + '</p>' +
            '<p style="margin:0 0 16px;color:#718096;font-size:13px;">Sorteio: ' + formatarDataISO(rifaAtiva.data_sorteio) +
            ' • Fim das vendas: ' + formatarDataISO(rifaAtiva.data_fim_vendas) +
            ' • Preço: ' + moedaBR.format(rifaAtiva.preco_unitario) + '</p>' +
            '<div style="display:grid;grid-template-columns:repeat(10,1fr);gap:6px;">' + cells + '</div>' +
            '<p style="margin:16px 0 0;color:#718096;font-size:12px;">Cinza = vendido • Roxo = disponível</p>';
        document.body.appendChild(node);
        html2canvas(node, { scale: 2, backgroundColor: '#ffffff' }).then(function (canvas) {
            var link = document.createElement('a');
            link.download = 'rifa_' + rifaAtiva.id + '.png';
            link.href = canvas.toDataURL('image/png');
            link.click();
            mostrarToast('Imagem gerada!', 'ok');
        }).catch(function (e) {
            mostrarToast('Erro ao gerar imagem: ' + e.message, 'erro');
        }).finally(function () {
            node.remove();
        });
    }

    // ---------- Demonstração inicial (somente admin) ----------
    function semearDemonstracao() {
        if (!adminAutenticado) return Promise.resolve();
        if (localStorage.getItem('rifaDemoSeed')) return Promise.resolve();
        localStorage.setItem('rifaDemoSeed', '1');
        if (rifaAtiva || historicoRifas.length) return Promise.resolve();
        var compradores = [
            { nome: 'Ana Beatriz Souza', telefone: '11987654321', email: 'ana@email.com' },
            { nome: 'Carlos Eduardo Lima', telefone: '21996543210', email: 'carlos@email.com' },
            { nome: 'Mariana Ferreira Costa', telefone: '31985432109', email: 'mari@email.com' },
            { nome: 'Rafael Almeida Pinto', telefone: '41994321098', email: 'rafa@email.com' },
            { nome: 'Juliana Rocha Mendes', telefone: '51983210987', email: 'ju@email.com' }
        ];
        var numeros = [3, 7, 12, 18, 25, 31, 42, 55, 63, 77, 84, 96, 101, 118, 129, 134, 147, 152, 166, 171, 183, 190, 199];
        return apiRifa('/rifa/criar', 'POST', {
            nome: 'Demo: Rifa Beneficente',
            descricao: 'Cesta de Natal + Pix de R$ 500',
            custo_item: 350,
            preco_unitario: 10,
            minimo: 1,
            maximo: 200,
            data_fim_vendas: dataFutura(20),
            data_sorteio: dataFutura(25)
        }).then(function () {
            var ids = [];
            var seq = Promise.resolve();
            compradores.forEach(function (c) {
                seq = seq.then(function () {
                    return apiRifa('/rifa/cadastrar-comprador', 'POST', c).then(function (r) { ids.push(r.comprador_id); });
                });
            });
            return seq.then(function () {
                var s2 = Promise.resolve();
                numeros.forEach(function (n, i) {
                    s2 = s2.then(function () {
                        return apiRifa('/rifa/vender', 'POST', { numero: n, comprador_id: ids[i % ids.length] });
                    });
                });
                return s2;
            });
        }).then(function () {
            mostrarToast('Dados de demonstração carregados. Use "Limpar demonstração" para removê-los.', 'ok');
            return carregarRifa();
        }).catch(function () { /* servidor indisponível: mantém estado vazio */ });
    }

    // ---------- Modal Alterar Senha ----------
    function abrirModalAlterarSenha() {
        $('senhaAtual').value = '';
        $('senhaNova').value = '';
        $('senhaConfirmar').value = '';
        abrirModal('modalAlterarSenha');
    }

    function alterarSenha() {
        var atual = $('senhaAtual').value;
        var nova = $('senhaNova').value;
        var confirmar = $('senhaConfirmar').value;

        if (!atual || !nova || !confirmar) {
            mostrarToast('Preencha todos os campos.', 'erro');
            return;
        }
        if (nova.length < 6) {
            mostrarToast('A nova senha deve ter pelo menos 6 caracteres.', 'erro');
            return;
        }
        if (nova !== confirmar) {
            mostrarToast('As senhas novas não coincidem.', 'erro');
            return;
        }

        fetch('/admin/alterar-senha', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                senha_atual: atual,
                senha_nova: nova,
                confirmar_nova: confirmar
            })
        }).then(function (r) { return r.json(); }).then(function (data) {
            if (data.erro) {
                mostrarToast(data.erro, 'erro');
                return;
            }
            fecharModal('modalAlterarSenha');
            mostrarToast('Senha alterada! Faça login novamente.', 'ok');
            setTimeout(function () {
                window.location.href = '/admin/login';
            }, 1500);
        });
    }

    // ---------- Vinculação ----------
    function bind(id, evt, fn) {
        var el = $(id);
        if (!el) return;
        if (el.getAttribute('onclick')) return;
        el.addEventListener(evt, fn);
    }

    function init() {
        var banner = $('rifaLoadBanner');
        if (banner) banner.style.display = 'none';

        bind('btnVisaoAdmin', 'click', function () { mudarVisaoRifa('admin'); });
        bind('btnVisaoSorteio', 'click', function () { mudarVisaoRifa('sorteio'); });
        bind('btnVoltarAdmin', 'click', function () { mudarVisaoRifa('admin'); });
        bind('btnCriarRifaEmpty', 'click', abrirModalNovaRifa);
        bind('btnNovaRifaHeader', 'click', abrirModalNovaRifa);
        bind('btnEditarRifa', 'click', abrirModalEditar);
        bind('btnExcluirRifa', 'click', excluirRifa);
        bind('btnEncerrarRifa', 'click', encerrarRifa);
        bind('btnCadastrarComprador', 'click', abrirModalCadastrarComprador);
        bind('btnGerarImagem', 'click', gerarImagemRifa);
        bind('btnSortearRifa', 'click', sortearRifa);
        bind('btnConfirmarNovaRifa', 'click', criarNovaRifa);
        bind('btnConfirmarEditar', 'click', salvarEdicao);
        bind('btnConfirmarComprador', 'click', cadastrarComprador);
        bind('btnConfirmarVenda', 'click', confirmarVenda);
        bind('btnLimparDemo', 'click', limparDemo);
        bind('btnDetLiberar', 'click', function () {
            fecharModal('modalDetalheNumero');
            liberarNumero(numeroDetalhe);
        });
        bind('btnDetTrocar', 'click', trocarComprador);
        bind('btnConfirmarAlterarSenha', 'click', alterarSenha);
        bind('buscaNumero', 'input', filtrarNumeros);
        bind('selectComprador', 'change', toggleNovoCompradorInline);
        bind('sortRifa', 'change', function () {
            ordemRifa = $('sortRifa').value;
            renderGrid();
        });

        document.querySelectorAll('.btn-filtro').forEach(function (b) {
            if (b.getAttribute('onclick')) return;
            b.addEventListener('click', function () { setFiltroRifa(b.dataset.filtro); });
        });

        document.querySelectorAll('[data-fechar]').forEach(function (b) {
            b.addEventListener('click', function () { fecharModal(b.dataset.fechar); });
        });
        document.querySelectorAll('.modal-rifa').forEach(function (m) {
            m.addEventListener('click', function (e) { if (e.target === m) fecharModal(m.id); });
        });
        document.addEventListener('keydown', function (e) {
            if (e.key === 'Escape') document.querySelectorAll('.modal-rifa.aberto').forEach(function (m) { fecharModal(m.id); });
        });

        var grid = $('rifaGrid');
        if (grid) {
            grid.addEventListener('click', function (e) {
                var cell = e.target.closest('.rifa-numero');
                if (!cell || !rifaAtiva || !adminAutenticado || visaoRifa !== 'admin') return;
                var n = parseInt(cell.dataset.numero, 10);
                if ((rifaAtiva.numeros || {})[String(n)]) abrirDetalhe(n);
                else {
                    numeroSelecionado = n;
                    $('numeroVendaTitulo').textContent = n;
                    $('selectComprador').value = '';
                    var box = $('novoCompradorInline');
                    if (box) box.style.display = 'none';
                    abrirModal('modalVenderNumero');
                }
            });
            grid.addEventListener('keydown', function (e) {
                if (e.key !== 'Enter' && e.key !== ' ') return;
                var cell = e.target.closest('.rifa-numero');
                if (cell) { e.preventDefault(); cell.click(); }
            });
        }

        var lista = $('listaHistorico');
        if (lista) lista.addEventListener('click', function (e) {
            var btn = e.target.closest('[data-excluir]');
            if (!btn) return;
            excluirDoHistorico(btn.dataset.excluir);
        });

        if (typeof window.mudarTab === 'function' && !window.__rifaTabWrapped) {
            window.__rifaTabWrapped = true;
            var original = window.mudarTab;
            window.mudarTab = function (tipo) {
                original(tipo);
                if (tipo === 'rifa') carregarRifa();
            };
        }

        // Verifica autenticação antes de renderizar (evita flash da UI admin)
        verificarAutenticacao().then(function () {
            carregarRifa().then(semearDemonstracao);
        });
    }

    // ---------- Globais (compatibilidade com onclick inline) ----------
    window.mudarVisaoRifa = mudarVisaoRifa;
    window.abrirModalNovaRifa = abrirModalNovaRifa;
    window.abrirModalCadastrarComprador = abrirModalCadastrarComprador;
    window.abrirModalEditar = abrirModalEditar;
    window.abrirModalAlterarSenha = abrirModalAlterarSenha;
    window.fecharModal = fecharModal;
    window.criarNovaRifa = criarNovaRifa;
    window.salvarEdicao = salvarEdicao;
    window.excluirRifa = excluirRifa;
    window.cadastrarComprador = cadastrarComprador;
    window.confirmarVenda = confirmarVenda;
    window.sortearRifa = sortearRifa;
    window.encerrarRifa = encerrarRifa;
    window.gerarImagemRifa = gerarImagemRifa;
    window.setFiltroRifa = setFiltroRifa;
    window.filtrarNumeros = filtrarNumeros;
    window.toggleNovoCompradorInline = toggleNovoCompradorInline;
    window.carregarRifa = carregarRifa;

    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
    else init();
})();