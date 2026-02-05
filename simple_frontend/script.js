const form = document.getElementById('testerForm');
const apiKeyInput = document.getElementById('apiKey');
const endpointInput = document.getElementById('endpoint');
const languageInput = document.getElementById('language');
const audioBase64Input = document.getElementById('audioBase64');
const responseSection = document.getElementById('responseSection');
const responseContent = document.getElementById('responseContent');
const loadingDiv = document.getElementById('loading');

form.addEventListener('submit', async (e) => {
  e.preventDefault();

  const apiKey = apiKeyInput.value.trim();
  const endpoint = endpointInput.value.trim();
  const language = languageInput.value.trim();
  const audioBase64 = audioBase64Input.value.trim();
  const audioFormat = 'mp3';

  // Validate inputs
  if (!apiKey || !endpoint || !language || !audioBase64) {
    alert('Please fill in all required fields');
    return;
  }

  // Validate endpoint URL
  if (!endpoint.startsWith('http://') && !endpoint.startsWith('https://')) {
    alert('Endpoint URL must start with http:// or https://');
    return;
  }

  // Validate Base64
  if (!isValidBase64(audioBase64)) {
    alert('Invalid Base64 format. Please enter valid base64-encoded audio.');
    return;
  }

  // Show loading
  loadingDiv.classList.remove('hidden');
  responseSection.classList.add('hidden');

  try {
    const payload = {
      language,
      audioFormat,
      audioBase64
    };

    const headers = {
      'Content-Type': 'application/json'
    };

    // Only add x-api-key if provided
    if (apiKey) {
      headers['x-api-key'] = apiKey;
    }

    const res = await fetch(endpoint, {
      method: 'POST',
      headers,
      body: JSON.stringify(payload)
    });

    const data = await res.json();

    // Display response
    loadingDiv.classList.add('hidden');
    responseSection.classList.remove('hidden');
    responseContent.innerHTML = `<pre>${JSON.stringify(data, null, 2)}</pre>`;

    // Show status with styling
    if (res.ok && data.status === 'success') {
      responseContent.style.borderColor = '#48bb78';
      responseContent.style.borderLeftWidth = '4px';
      responseContent.innerHTML += `<p style="color: #22543d; margin-top: 10px; padding-top: 10px; border-top: 1px solid #c6f6d5;">✓ Success (HTTP ${res.status})</p>`;
    } else {
      responseContent.style.borderColor = '#f56565';
      responseContent.style.borderLeftWidth = '4px';
      responseContent.innerHTML += `<p style="color: #742a2a; margin-top: 10px; padding-top: 10px; border-top: 1px solid #fed7d7;">✗ Error (HTTP ${res.status})</p>`;
    }
  } catch (err) {
    loadingDiv.classList.add('hidden');
    responseSection.classList.remove('hidden');
    responseContent.innerHTML = `<pre style="color: #c53030;">Error: ${err.message}</pre>`;
    responseContent.style.borderColor = '#f56565';
    responseContent.style.borderLeftWidth = '4px';
  }
});

function isValidBase64(str) {
  if (!str || str.length === 0) return false;
  const base64Regex = /^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/;
  const trimmed = str.replace(/\s+/g, '');
  return base64Regex.test(trimmed) && trimmed.length > 0;
}