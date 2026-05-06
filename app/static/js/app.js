const App = {
    token: null,

    async init() {
        // Check stored token
        const stored = localStorage.getItem('claude_chat_token');
        if (stored) {
            this.token = stored;
            API.setToken(stored);
            this.showChat();
        }

        // Login
        document.getElementById('login-btn').addEventListener('click', () => this.handleLogin());
        document.getElementById('password-input').addEventListener('keydown', (e) => {
            if (e.key === 'Enter') this.handleLogin();
        });

        // New conversation
        document.getElementById('new-chat-btn').addEventListener('click', () => this.createConversation());

        // Send message
        document.getElementById('send-btn').addEventListener('click', () => Chat.sendMessage());

        // Auto-resize textarea
        const input = document.getElementById('message-input');
        input.addEventListener('input', () => {
            input.style.height = 'auto';
            input.style.height = Math.min(input.scrollHeight, 150) + 'px';
        });
        input.addEventListener('keydown', (e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                Chat.sendMessage();
            }
        });

        // Logout
        document.getElementById('logout-btn').addEventListener('click', () => this.logout());

        // Stats
        document.getElementById('stats-btn').addEventListener('click', () => this.toggleStats());
        document.getElementById('close-stats-btn').addEventListener('click', () => this.hideStats());
    },

    async handleLogin() {
        const username = document.getElementById('username-input').value;
        const password = document.getElementById('password-input').value;
        const errorEl = document.getElementById('login-error');
        if (!username) {
            errorEl.textContent = '请输入用户名';
            errorEl.classList.remove('hidden');
            return;
        }
        try {
            const data = await API.login(username, password);
            this.token = data.access_token;
            API.setToken(data.access_token);
            localStorage.setItem('claude_chat_token', data.access_token);
            errorEl.classList.add('hidden');
            this.showChat();
        } catch (e) {
            errorEl.textContent = e.message;
            errorEl.classList.remove('hidden');
        }
    },

    async showChat() {
        document.getElementById('login-screen').classList.add('hidden');
        document.getElementById('chat-screen').classList.remove('hidden');
        await this.refreshConversations();
        // Select the first conversation or create one
        const items = document.querySelectorAll('.conv-item');
        if (items.length > 0) {
            items[0].click();
        } else {
            await this.createConversation();
        }
    },

    logout() {
        this.token = null;
        API.setToken(null);
        localStorage.removeItem('claude_chat_token');
        document.getElementById('chat-screen').classList.add('hidden');
        document.getElementById('login-screen').classList.remove('hidden');
        document.getElementById('password-input').value = '';
        document.getElementById('messages-container').innerHTML = '';
    },

    async refreshConversations() {
        try {
            const convs = await API.listConversations();
            const list = document.getElementById('conv-list');
            list.innerHTML = '';
            for (const conv of convs) {
                const item = document.createElement('div');
                item.className = 'conv-item';
                item.dataset.id = conv.id;
                if (conv.id === Chat.currentConvId) item.classList.add('active');

                const title = document.createElement('span');
                title.className = 'title';
                title.textContent = conv.title;
                item.appendChild(title);

                const del = document.createElement('button');
                del.className = 'del-btn';
                del.textContent = '✕';
                del.addEventListener('click', async (e) => {
                    e.stopPropagation();
                    await API.deleteConversation(conv.id);
                    await this.refreshConversations();
                    if (Chat.currentConvId === conv.id) {
                        Chat.currentConvId = null;
                        document.getElementById('messages-container').innerHTML =
                            '<div id="welcome" class="welcome"><h2>选择或新建一个对话开始聊天</h2></div>';
                        const first = document.querySelector('.conv-item');
                        if (first) first.click();
                    }
                });
                item.appendChild(del);

                item.addEventListener('click', async () => {
                    await Chat.loadConversation(conv.id);
                });

                list.appendChild(item);
            }
        } catch (e) {
            if (e.message.includes('401') || e.message.includes('unauthorized')) {
                this.logout();
            }
        }
    },

    async createConversation() {
        try {
            const data = await API.createConversation();
            Chat.currentConvId = data.id;
            await this.refreshConversations();
            document.getElementById('messages-container').innerHTML = '';
            const item = document.querySelector(`.conv-item[data-id="${data.id}"]`);
            if (item) item.click();
        } catch (e) {
            console.error('创建对话失败', e);
        }
    },

    async toggleStats() {
        const panel = document.getElementById('stats-panel');
        if (panel.classList.contains('hidden')) {
            await this.showStats();
        } else {
            this.hideStats();
        }
    },

    async showStats() {
        const panel = document.getElementById('stats-panel');
        const content = document.getElementById('stats-content');
        panel.classList.remove('hidden');

        try {
            const stats = await API.getStats();
            content.innerHTML = `
                <div class="stats-grid">
                    <div class="stat-card">
                        <div class="value">${this.formatNumber(stats.today.total_input + stats.today.total_output)}</div>
                        <div class="label">今日 Tokens</div>
                    </div>
                    <div class="stat-card">
                        <div class="value">${this.formatNumber(stats.total.total_input + stats.total.total_output)}</div>
                        <div class="label">累计 Tokens</div>
                    </div>
                    <div class="stat-card">
                        <div class="value">$${stats.cost_estimate.total.toFixed(4)}</div>
                        <div class="label">预估总费用</div>
                    </div>
                </div>
                <h4 style="margin-bottom:0.5rem;">各对话用量</h4>
                <table class="stats-table">
                    <thead><tr><th>对话</th><th>输入 Tokens</th><th>输出 Tokens</th></tr></thead>
                    <tbody>
                        ${stats.per_conversation.map(c => `
                            <tr>
                                <td>${c.title}</td>
                                <td>${this.formatNumber(c.input_tokens)}</td>
                                <td>${this.formatNumber(c.output_tokens)}</td>
                            </tr>
                        `).join('')}
                    </tbody>
                </table>
            `;
        } catch (e) {
            content.innerHTML = '<p class="error">加载统计失败</p>';
        }
    },

    hideStats() {
        document.getElementById('stats-panel').classList.add('hidden');
    },

    formatNumber(n) {
        return n.toLocaleString();
    },
};

// Start app
document.addEventListener('DOMContentLoaded', () => App.init());
