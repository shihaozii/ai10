const Chat = {
    currentConvId: null,
    currentStreamAbort: null,

    // Simple Markdown-like renderer
    renderMarkdown(text) {
        // Escape HTML
        let html = text
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;');

        // Code blocks
        html = html.replace(/```(\w*)\n([\s\S]*?)```/g, (_, lang, code) => {
            const langClass = lang ? ` class="lang-${lang}"` : '';
            return `<pre><code${langClass}>${code.trim()}</code></pre>`;
        });

        // Inline code
        html = html.replace(/`([^`]+)`/g, '<code>$1</code>');

        // Bold and italic
        html = html.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
        html = html.replace(/\*([^*]+)\*/g, '<em>$1</em>');

        // Blockquotes
        html = html.replace(/^&gt;\s?(.*)$/gm, '<blockquote>$1</blockquote>');

        // Unordered lists
        html = html.replace(/^- (.+)$/gm, '<li>$1</li>');
        html = html.replace(/(<li>.*<\/li>\n?)+/g, '<ul>$&</ul>');

        // Ordered lists
        html = html.replace(/^\d+\.\s(.+)$/gm, '<li>$1</li>');

        // Newlines to paragraphs
        const paragraphs = html.split('\n\n').map(p => {
            const trimmed = p.trim();
            if (!trimmed) return '';
            if (trimmed.startsWith('<pre>') || trimmed.startsWith('<ul>') || trimmed.startsWith('<blockquote>')) return trimmed;
            return `<p>${trimmed.replace(/\n/g, '<br>')}</p>`;
        }).join('');

        return paragraphs;
    },

    scrollToBottom() {
        const container = document.getElementById('messages-container');
        container.scrollTop = container.scrollHeight;
    },

    addMessage(role, content, tokens = null) {
        const container = document.getElementById('messages-container');
        const welcome = document.getElementById('welcome');
        if (welcome) welcome.style.display = 'none';

        const div = document.createElement('div');
        div.className = `message ${role}`;

        const header = document.createElement('div');
        header.className = 'message-header';
        header.textContent = role === 'user' ? '你' : 'Claude';
        div.appendChild(header);

        const bubble = document.createElement('div');
        bubble.className = 'message-bubble';

        if (role === 'assistant') {
            bubble.innerHTML = this.renderMarkdown(content);
        } else {
            bubble.textContent = content;
        }
        div.appendChild(bubble);

        if (tokens) {
            const tokenInfo = document.createElement('div');
            tokenInfo.className = 'message-tokens';
            tokenInfo.textContent = `输入: ${tokens.input_tokens} · 输出: ${tokens.output_tokens} tokens`;
            div.appendChild(tokenInfo);
        }

        container.appendChild(div);
        this.scrollToBottom();
        return bubble;
    },

    startStreaming() {
        const container = document.getElementById('messages-container');
        const welcome = document.getElementById('welcome');
        if (welcome) welcome.style.display = 'none';

        const div = document.createElement('div');
        div.className = 'message assistant streaming';

        const header = document.createElement('div');
        header.className = 'message-header';
        header.textContent = 'Claude';
        div.appendChild(header);

        const bubble = document.createElement('div');
        bubble.className = 'message-bubble streaming-cursor';
        bubble.textContent = '';
        div.appendChild(bubble);

        container.appendChild(div);
        this.scrollToBottom();

        return {
            element: div,
            bubble: bubble,
            content: '',
            update(text) {
                this.content += text;
                // For streaming, render progressively
                this.bubble.innerHTML = Chat.renderMarkdown(this.content);
                Chat.scrollToBottom();
            },
            finalize(usage) {
                this.bubble.classList.remove('streaming-cursor');
                this.element.classList.remove('streaming');
                if (usage) {
                    const tokenInfo = document.createElement('div');
                    tokenInfo.className = 'message-tokens';
                    tokenInfo.textContent = `输入: ${usage.input_tokens} · 输出: ${usage.output_tokens} tokens`;
                    this.element.appendChild(tokenInfo);
                }
            },
        };
    },

    async loadConversation(convId) {
        this.currentConvId = convId;
        const container = document.getElementById('messages-container');
        container.innerHTML = '';

        // Highlight sidebar
        document.querySelectorAll('.conv-item').forEach(el => el.classList.remove('active'));
        const sidebarItem = document.querySelector(`.conv-item[data-id="${convId}"]`);
        if (sidebarItem) sidebarItem.classList.add('active');

        // Load messages
        const messages = await API.getMessages(convId);
        for (const msg of messages) {
            const tokens = msg.input_tokens ? { input_tokens: msg.input_tokens, output_tokens: msg.output_tokens || 0 } : null;
            this.addMessage(msg.role, msg.content, tokens);
        }
    },

    sendMessage() {
        const input = document.getElementById('message-input');
        const text = input.value.trim();
        if (!text || !this.currentConvId) return;

        input.value = '';
        input.style.height = 'auto';

        this.addMessage('user', text);

        const stream = this.startStreaming();
        const sendBtn = document.getElementById('send-btn');
        sendBtn.disabled = true;

        this.currentStreamAbort = API.streamChat(
            this.currentConvId,
            text,
            (event) => {
                if (event.type === 'text') {
                    stream.update(event.content);
                } else if (event.type === 'done') {
                    stream.finalize(event.usage);
                    sendBtn.disabled = false;
                    App.refreshConversations();
                } else if (event.type === 'error') {
                    stream.bubble.textContent = '错误: ' + event.message;
                    stream.bubble.classList.remove('streaming-cursor');
                    stream.element.classList.remove('streaming');
                    sendBtn.disabled = false;
                }
            },
            (errorMsg) => {
                stream.bubble.textContent = '错误: ' + errorMsg;
                stream.bubble.classList.remove('streaming-cursor');
                stream.element.classList.remove('streaming');
                sendBtn.disabled = false;
            }
        );
    },
};
