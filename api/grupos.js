// Contagem dos grupos de WhatsApp, digitada no próprio painel.
// GET devolve a última contagem; POST (com o PIN) grava uma nova. Fica no Vercel Blob, fora do GitHub.
const { put, get } = require('@vercel/blob');
const ARQ = 'grupos.json';

async function ler() {
  try {
    const r = await get(ARQ, { access: 'private', useCache: false });
    if (!r || !r.stream) return null;
    return JSON.parse(await new Response(r.stream).text());
  } catch (e) { return null; }
}

module.exports = async (req, res) => {
  res.setHeader('Cache-Control', 'no-store');
  if (req.method === 'GET') return res.status(200).json((await ler()) || {});
  if (req.method !== 'POST') return res.status(405).json({ ok: false });
  const b = typeof req.body === 'string' ? JSON.parse(req.body || '{}') : (req.body || {});
  const pin = (process.env.GRUPOS_PIN || '').trim();
  if (!pin || String(b.pin || '').trim() !== pin) return res.status(401).json({ ok: false, erro: 'PIN incorreto' });
  const membros = (Array.isArray(b.membros) ? b.membros : []).map(Number).filter(n => Number.isFinite(n) && n >= 0 && n < 1e6).map(Math.round).slice(0, 30);
  if (!membros.length) return res.status(400).json({ ok: false, erro: 'Informe ao menos um grupo' });
  const agora = new Date(Date.now() - 3 * 3600e3);
  const p = n => String(n).padStart(2, '0');
  // histórico: uma contagem por dia (a última do dia vale), para calcular a saída dos grupos
  const dia = agora.toISOString().slice(0, 10);
  const ant = (await ler()) || {};
  let hist = Array.isArray(ant.hist) ? ant.hist : (Array.isArray(ant.membros) ? [{ d: '2026-12-09', membros: ant.membros }] : []);
  hist = hist.filter(x => x.d !== dia).concat([{ d: dia, membros }]).slice(-90);
  const dado = { membros, atualizado: `${p(agora.getUTCDate())}/${p(agora.getUTCMonth() + 1)} às ${p(agora.getUTCHours())}h${p(agora.getUTCMinutes())}`, hist };
  await put(ARQ, JSON.stringify(dado), { access: 'private', allowOverwrite: true, addRandomSuffix: false, contentType: 'application/json' });
  return res.status(200).json({ ok: true, ...dado });
};
