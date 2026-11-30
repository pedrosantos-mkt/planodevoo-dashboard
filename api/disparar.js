// Chamado pelo Vercel Cron 6x por dia: inicia o workflow do painel no GitHub
// (o "schedule" do GitHub atrasa ou pula rodadas).
module.exports = async (req, res) => {
  const segredo = process.env.CRON_SECRET;
  if (!segredo || req.headers.authorization !== `Bearer ${segredo}`) return res.status(401).json({ ok: false });
  const token = (process.env.GITHUB_DISPATCH_TOKEN || '').trim();
  if (!token) return res.status(500).json({ ok: false, erro: 'token ausente' });
  const r = await fetch('https://api.github.com/repos/pedrosantos-mkt/planodevoo-dashboard/actions/workflows/atualizar.yml/dispatches', {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${token}`,
      Accept: 'application/vnd.github+json',
      'X-GitHub-Api-Version': '2022-11-28',
      'User-Agent': 'agendador-planodevoo',
    },
    body: JSON.stringify({ ref: 'main' }),
  });
  if (!r.ok) console.error('GitHub respondeu', r.status);
  return res.status(r.ok ? 200 : 502).json({ ok: r.ok, status: r.status });
};
