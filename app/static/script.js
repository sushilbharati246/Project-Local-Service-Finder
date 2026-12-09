document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('form').forEach(form => {
    form.addEventListener('submit', event => {
      const button = event.submitter;
      if (button && /suspend|reject/i.test(button.textContent) && !window.confirm('Confirm this account action?')) event.preventDefault();
    });
  });
});
