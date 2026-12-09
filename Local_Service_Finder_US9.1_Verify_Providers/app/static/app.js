document.querySelectorAll('form').forEach(form => {
  form.addEventListener('submit', event => {
    if (/approve|reject|suspend|reactivate/.test(form.action) && !window.confirm('Confirm this account decision?')) event.preventDefault();
  });
});
