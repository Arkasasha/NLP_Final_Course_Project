const form = document.getElementById('ask-form');
const questionInput = document.getElementById('question');
const button = document.getElementById('ask-button');
const results = document.getElementById('results');

function node(tag, className, value) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (value !== undefined) element.textContent = value;
  return element;
}

function pdfLink(url, label) {
  const link = node('a', 'source', label);
  if (/^https:\/\//i.test(url)) {
    link.href = url;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
  }
  return link;
}

function showResponse(data) {
  results.replaceChildren();
  results.hidden = false;
  const answer = node('article', `card result-card${data.refused ? ' refusal' : ''}`);
  answer.append(node('h2', '', data.refused ? 'No supported answer found' : 'Extracted answer'));
  answer.append(node('p', 'answer', data.refused ? data.refusal_message : data.key_sentence || 'No sentence was selected. Read the cited passage below.'));
  if (data.best_passage) {
    const passage = data.best_passage;
    answer.append(node('p', 'meta', `${passage.model} · ${passage.year} · PDF page ${passage.page}`));
    answer.append(pdfLink(passage.source_url, 'Open cited PDF page ↗'));
  }
  answer.append(node('p', 'meta', `Intent: ${data.intent} · ${data.passages.length} passages found`));
  results.append(answer);

  if (data.passages.length) {
    const panel = node('section', 'card result-card');
    panel.append(node('h2', '', 'Ranked passages'));
    const list = node('ol', 'ranked');
    for (const passage of data.passages) {
      const item = node('li');
      item.append(node('span', 'pill', `${passage.model} · ${passage.year} · page ${passage.page}`));
      item.append(node('p', '', passage.text));
      item.append(pdfLink(passage.source_url, 'View PDF page ↗'));
      list.append(item);
    }
    panel.append(list);
    results.append(panel);
  }
}

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const question = questionInput.value.trim();
  if (!question) return;
  button.disabled = true;
  button.textContent = 'Searching…';
  results.hidden = false;
  results.replaceChildren(node('p', 'meta', 'Searching the manuals…'));
  try {
    const response = await fetch('/ask', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({question, top_k: 5}),
    });
    if (!response.ok) throw new Error(`Request failed (${response.status})`);
    showResponse(await response.json());
  } catch (error) {
    results.replaceChildren(node('p', 'error', `Search failed: ${error.message}`));
  } finally {
    button.disabled = false;
    button.textContent = 'Search manuals →';
  }
});
