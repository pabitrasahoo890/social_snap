document.addEventListener('DOMContentLoaded', function() {
    const conversationId = document.getElementById('chat-script').dataset.conversationId;
    const requestUser = document.getElementById('chat-script').dataset.requestUser;
    let chatSocket = null;

    function connect() {
        chatSocket = new WebSocket(
            'ws://'
            + window.location.host
            + '/ws/chat/'
            + conversationId
            + '/'
        );

        chatSocket.onopen = function(e) {
            console.log('Chat socket connected');
            chatSocket.send(JSON.stringify({
                'type': 'read_messages'
            }));
        };

        chatSocket.onmessage = function(e) {
            const data = JSON.parse(e.data);
            console.log(data);

            if (data.type === 'chat_message') {
                if (document.hidden) {
                    notifyMe(data.sender, data.message);
                }

                const messageArea = document.querySelector('#message-area');
                const messageElement = document.createElement('div');
                messageElement.classList.add('message');
                if (data.sender === requestUser) {
                    messageElement.classList.add('sent');
                } else {
                    messageElement.classList.add('received');
                }
                messageElement.innerHTML = `
                    <p>${data.message}</p>
                    <small>${data.created_at}</small>
                `;
                messageArea.appendChild(messageElement);
                messageArea.scrollTop = messageArea.scrollHeight;
            } else if (data.type === 'typing') {
                if (data.sender !== requestUser) {
                    document.querySelector('#typing-indicator').style.display = 'block';
                }
            } else if (data.type === 'stop_typing') {
                if (data.sender !== requestUser) {
                    document.querySelector('#typing-indicator').style.display = 'none';
                }
            } else if (data.type === 'messages_read') {
                data.message_ids.forEach(messageId => {
                    const messageElement = document.querySelector(`#message-${messageId}`);
                    if (messageElement) {
                        const readReceipt = messageElement.querySelector('.read-receipt');
                        if (readReceipt) {
                            readReceipt.innerHTML = '<i class="fas fa-check-double text-primary"></i>';
                        }
                    }
                });
            } else if (data.type === 'message_edited') {
                const messageElement = document.querySelector(`#message-${data.message_id} .message-text`);
                if (messageElement) {
                    messageElement.innerHTML = data.new_text + ' <small class="text-muted">(edited)</small>';
                }
            } else if (data.type === 'message_deleted') {
                const messageElement = document.querySelector(`#message-${data.message_id}`);
                if (messageElement) {
                    messageElement.innerHTML = '<p class="text-muted">This message was deleted.</p>';
                }
            }
        };

        chatSocket.onclose = function(e) {
            console.error('Chat socket closed unexpectedly. Reconnecting...');
            setTimeout(function() {
                connect();
            }, 1000);
        };
    }

    connect();

    document.querySelector('#chat-message-submit').onclick = function(e) {
        const messageInputDom = document.querySelector('#chat-message-input');
        const message = messageInputDom.value;
        const tempId = 'temp_' + new Date().getTime();

        chatSocket.send(JSON.stringify({
            'type': 'chat_message',
            'message': message,
            'temp_id': tempId
        }));

        const messageArea = document.querySelector('#message-area');
        const messageElement = document.createElement('div');
        messageElement.classList.add('message', 'sent');
        messageElement.id = tempId;
        messageElement.innerHTML = `
            <p>${message}</p>
            <small>Sending...</small>
        `;
        messageArea.appendChild(messageElement);
        messageArea.scrollTop = messageArea.scrollHeight;

        messageInputDom.value = '';
    };

    let typingTimer;
    const typingTimeout = 3000;
    const messageInput = document.querySelector('#chat-message-input');

    messageInput.addEventListener('keyup', () => {
        clearTimeout(typingTimer);
        chatSocket.send(JSON.stringify({
            'type': 'typing'
        }));
        typingTimer = setTimeout(() => {
            chatSocket.send(JSON.stringify({
                'type': 'stop_typing'
            }));
        }, typingTimeout);
    });

    // Edit and Delete message logic
    const messagesContainer = document.getElementById('messages-container');
    const editMessageModal = new bootstrap.Modal(document.getElementById('editMessageModal'));
    const editMessageTextarea = document.getElementById('editMessageTextarea');
    const saveEditMessageBtn = document.getElementById('saveEditMessageBtn');
    let messageToEdit = null;

    messagesContainer.addEventListener('click', function(e) {
        if (e.target.classList.contains('edit-message-btn')) {
            messageToEdit = e.target.closest('.message');
            const messageText = messageToEdit.querySelector('.message-text').textContent;
            editMessageTextarea.value = messageText;
            editMessageModal.show();
        } else if (e.target.classList.contains('delete-message-btn')) {
            const messageElement = e.target.closest('.message');
            const messageId = messageElement.id.split('-')[1];
            if (confirm('Are you sure you want to delete this message?')) {
                chatSocket.send(JSON.stringify({
                    'type': 'delete_message',
                    'message_id': messageId
                }));
            }
        }
    });

    saveEditMessageBtn.addEventListener('click', function() {
        const messageId = messageToEdit.id.split('-')[1];
        const newText = editMessageTextarea.value;
        chatSocket.send(JSON.stringify({
            'type': 'edit_message',
            'message_id': messageId,
            'new_text': newText
        }));
        editMessageModal.hide();
    });

    // Forward message logic
    const forwardMessageModal = document.getElementById('forwardMessageModal');
    const forwardConversationList = document.getElementById('forwardConversationList');
    const forwardSearchInput = document.getElementById('forward-search-input');
    let conversations = [];

    forwardMessageModal.addEventListener('show.bs.modal', function (event) {
        const button = event.relatedTarget;
        const messageId = button.getAttribute('data-message-id');
        const messageText = button.closest('.message').querySelector('.message-text').textContent;

        document.getElementById('forwardMessagePreviewText').textContent = messageText;
        document.getElementById('confirmForwardBtn').dataset.messageId = messageId;

        fetch('{% url "chat:conversation_list" %}?for_forwarding=true')
            .then(response => response.json())
            .then(data => {
                conversations = data.conversations;
                renderForwardList(conversations);
            });
    });

    forwardSearchInput.addEventListener('input', function() {
        const searchTerm = this.value.toLowerCase();
        const filteredConversations = conversations.filter(conv => conv.other_participant.username.toLowerCase().includes(searchTerm));
        renderForwardList(filteredConversations);
    });

    function renderForwardList(convos) {
        forwardConversationList.innerHTML = '';
        convos.forEach(conv => {
            const item = document.createElement('a');
            item.href = '#';
            item.classList.add('list-group-item', 'list-group-item-action');
            item.dataset.conversationId = conv.id;
            item.textContent = conv.other_participant.username;
            forwardConversationList.appendChild(item);
        });
    }

    document.getElementById('confirmForwardBtn').addEventListener('click', function() {
        const messageId = this.dataset.messageId;
        const selectedConversation = forwardConversationList.querySelector('.active');
        if (selectedConversation) {
            const targetConversationId = selectedConversation.dataset.conversationId;
            chatSocket.send(JSON.stringify({
                'type': 'forward_message',
                'message_id': messageId,
                'target_conversation_id': targetConversationId
            }));
            const modal = bootstrap.Modal.getInstance(forwardMessageModal);
            modal.hide();
        }
    });

    forwardConversationList.addEventListener('click', function(e) {
        if (e.target.classList.contains('list-group-item')) {
            e.preventDefault();
            const selected = forwardConversationList.querySelector('.active');
            if (selected) {
                selected.classList.remove('active');
            }
            e.target.classList.add('active');
        }
    });

    // In-chat search
    const inChatSearchBtn = document.getElementById('in-chat-search-btn');
    const inChatSearchBar = document.getElementById('in-chat-search-bar');
    const inChatSearchInput = document.getElementById('in-chat-search-input');
    const chatHeaderInfo = document.getElementById('chat-header-info');

    inChatSearchBtn.addEventListener('click', function(e) {
        e.preventDefault();
        inChatSearchBar.style.display = 'block';
        chatHeaderInfo.style.display = 'none';
        inChatSearchInput.focus();
    });

    let searchDebounceTimer;
    inChatSearchInput.addEventListener('input', function() {
        clearTimeout(searchDebounceTimer);
        searchDebounceTimer = setTimeout(() => {
            const query = this.value;
            fetch(`/chat/search_messages/${conversationId}/?q=${query}`)
                .then(response => response.json())
                .then(data => {
                    const messagesContainer = document.getElementById('messages-container');
                    messagesContainer.innerHTML = '';
                    data.messages.forEach(message => {
                        const messageElement = document.createElement('div');
                        messageElement.classList.add('message');
                        if (message.sender === requestUser) {
                            messageElement.classList.add('sent');
                        } else {
                            messageElement.classList.add('received');
                        }
                        messageElement.innerHTML = `
                            <p>${message.text}</p>
                            <small>${message.created_at}</small>
                        `;
                        messagesContainer.appendChild(messageElement);
                    });
                });
        }, 500);
    });

    // Browser notifications
    function notifyMe(sender, message) {
        if (!("Notification" in window)) {
            alert("This browser does not support desktop notification");
        } else if (Notification.permission === "granted") {
            new Notification(sender, { body: message });
        } else if (Notification.permission !== "denied") {
            Notification.requestPermission().then(function (permission) {
                if (permission === "granted") {
                    new Notification(sender, { body: message });
                }
            });
        }
    }

    if (Notification.permission !== "granted") {
        Notification.requestPermission();
    }
});