function StudioAccount({ locale }) {
  const [signedIn, setSignedIn] = _.useState(false);
  _.useEffect(() => {
    const controller = new AbortController();
    fetch('/api/auth/me', { cache: 'no-store', signal: controller.signal })
      .then(response => setSignedIn(response.ok))
      .catch(() => {});
    return () => controller.abort();
  }, []);
  const english = locale === 'en';
  if (!signedIn) {
    return N.jsx('a', { className: 'btn', href: '/api/auth/login',
      children: english ? 'Sign in with AeroCore' : 'Войти через AeroCore' });
  }
  return N.jsx('button', { type: 'button', className: 'btn',
    onClick: async () => {
      const result = await fetch('/api/auth/logout', { method: 'POST' });
      if (result.ok) location.reload();
    },
    children: english ? 'Sign out' : 'Выйти' });
}
