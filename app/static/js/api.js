const API = {
    base: '',  // same origin
    token: null,

    setToken(t) { this.token = t; },
    getToken() { return this.token; },

    headers() {
        const h = { 'Content-Type': 'application/json' };
        if (this.token) h['Authorization'] = `Bearer ${this.token}`;
        return h;
    },

    async login(username, password) {
        const res = await fetch(`${this.base}/api/auth/login`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ username, password }),
        });
        if (!res.ok) {
            const err = await res.json().catch(() => ({ detail: '登录失败' }));
            throw new Error(err.detail || '登录失败');
        }
        return res.json();
    },

    async listConversations() {
        const res = await fetch(`${this.base}/api/conversations`, { headers: this.headers() });
        return res.json();
    },

    async createConversation(title = '新对话') {
        const res = await fetch(`${this.base}/api/conversations`, {
            method: 'POST',
            headers: this.headers(),
            body: JSON.stringify({ title }),
        });
        return res.json();
    },

    async updateConversation(id, title) {
        await fetch(`${this.base}/api/conversations/${id}`, {
            method: 'PUT',
            headers: this.headers(),
            body: JSON.stringify({ title }),
        });
    },

    async deleteConversation(id) {
        await fetch(`${this.base}/api/conversations/${id}`, {
            method: 'DELETE',
            headers: this.headers(),
        });
    },

    async getMessages(convId) {
        const res = await fetch(`${this.base}/api/conversations/${convId}/messages`, {
            headers: this.headers(),
        });
        return res.json();
    },

    async getStats() {
        const res = await fetch(`${this.base}/api/stats`, { headers: this.headers() });
        return res.json();
    },

    streamChat(convId, message, onEvent, onError) {
        const controller = new AbortController();

        fetch(`${this.base}/api/chat/stream`, {
            method: 'POST',
            headers: this.headers(),
            body: JSON.stringify({ conversation_id: convId, message }),
            signal: controller.signal,
        }).then(async (response) => {
            if (!response.ok) {
                const err = await response.json().catch(() => ({ detail: `HTTP ${response.status}` }));
                onError(err.detail || '请求失败');
                return;
            }
            const reader = response.body.getReader();
            const decoder = new TextDecoder();
            let buffer = '';

            try {
                while (true) {
                    const { done, value } = await reader.read();
                    if (done) break;
                    buffer += decoder.decode(value, { stream: true });

                    const lines = buffer.split('\n');
                    buffer = lines.pop() || '';

                    for (const line of lines) {
                        const trimmed = line.trim();
                        if (trimmed.startsWith('data: ')) {
                            try {
                                const data = JSON.parse(trimmed.slice(6));
                                onEvent(data);
                            } catch (e) {
                                // ignore malformed JSON
                            }
                        }
                    }
                }
            } catch (e) {
                if (e.name !== 'AbortError') {
                    onError('连接中断');
                }
            }
        }).catch((err) => {
            if (err.name !== 'AbortError') {
                onError('网络错误: ' + err.message);
            }
        });

        return () => controller.abort();
    },
};
