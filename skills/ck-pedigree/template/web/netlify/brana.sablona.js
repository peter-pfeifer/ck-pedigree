// Prihlasovacia brána pre Netlify (Edge Function). Súbor edge-functions/brana.js z tejto šablóny
// vyrába tools/export_web.py – ručne neupravovať. Odpoveď na rodinnú otázku tu nie je, len jej odtlačok (SHA-256),
// ktorý prihlasovacia stránka uloží do cookie.
const HASHES = {{HASHES}};   // prijaté odpovede (ck-pedigree: odpoveď môže byť zoznam)

export default async (request, context) => {
  const url = new URL(request.url);
  if (url.pathname === '/prihlaseni.html') return context.next();
  if (HASHES.includes(context.cookies.get('rodokmen'))) {
    const res = await context.next();
    res.headers.set('X-Robots-Tag', 'noindex, nofollow');
    return res;
  }
  const login = await fetch(new URL('/prihlaseni.html', url));
  return new Response(await login.text(), {
    status: 401,
    headers: { 'content-type': 'text/html; charset=utf-8', 'cache-control': 'no-store', 'x-robots-tag': 'noindex, nofollow' },
  });
};

export const config = { path: '/*' };
