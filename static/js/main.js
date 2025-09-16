$(document).ready(function() {
    // CSRF Token setup for AJAX
    const csrftoken = $('[name=csrfmiddlewaretoken]').val();
    $.ajaxSetup({
        beforeSend: function(xhr, settings) {
            if (!/^(GET|HEAD|OPTIONS|TRACE)$/i.test(settings.type) && !this.crossDomain) {
                xhr.setRequestHeader("X-CSRFToken", csrftoken);
            }
        }
    });

    // Delegated Like functionality
    $(document).on('click', '.like-btn', function() {
        const button = $(this);
        const postId = button.data('post-id');
        const icon = button.find('i');
        const likesCountSpan = button.closest('.card-body, .card-footer').find('.likes-count');

        $.ajax({
            url: `/post/${postId}/like/`,
            method: 'POST',
            success: function(data) {
                if (data.liked) {
                    icon.removeClass('far').addClass('fas text-danger');
                } else {
                    icon.removeClass('fas text-danger').addClass('far');
                }
                likesCountSpan.text(data.likes_count);
                const likeText = likesCountSpan.next('span');
                likeText.text(data.likes_count === 1 ? ' like' : ' likes');
            },
            error: function() {
                alert('Error processing like.');
            }
        });
    });

    

    // Delegated Comment form submission
    $(document).on('submit', '.comment-form', function(e) {
        e.preventDefault();
        const form = $(this);
        const postId = form.data('post-id');
        const input = form.find('input[name="text"]');
        const commentList = form.closest('.post-card, .post-detail-card').find('.comments-list');
        const commentsCountSpan = form.closest('.post-card, .post-detail-card').find('.comments-count');

        $.ajax({
            url: form.attr('action'),
            method: 'POST',
            data: form.serialize(),
            success: function(data) {
                if (data.success) {
                    input.val('');
                    if (data.parent_id) {
                        // If it's a reply, append to the replies-list of the parent comment
                        const parentCommentElement = $(`#comment-${data.parent_id}`);
                        const repliesList = parentCommentElement.find('.replies-list:first');
                        console.log('Parent Comment Element:', parentCommentElement);
                        console.log('Replies List:', repliesList);
                        if (repliesList.length) {
                            repliesList.append(data.comment_html);
                        } else {
                            console.error('Replies list not found for parent comment:', data.parent_id);
                        }
                    } else {
                        // If it's a top-level comment, append to the main comments-list
                        commentList.append(data.comment_html);
                    }
                    // Hide the reply form after submission
                    form.closest('.reply-form-container').hide();
                    console.log('Comment added successfully. Parent ID:', data.parent_id, 'Comments Count:', data.comments_count);
                    if(commentsCountSpan.length) {
                        commentsCountSpan.text(data.comments_count);
                    }
                } else {
                    alert('Error adding comment.');
                }
            },
            error: function() {
                alert('Error submitting comment form.');
            }
        });
    });

    // Toggle reply form visibility
    $(document).on('click', '.reply-btn', function() {
        const commentId = $(this).data('comment-id');
        $(`#reply-form-${commentId}`).toggle();
        $(`#reply-form-${commentId}`).find('input[name="text"]').focus();
    });

    // Delegated Delete comment functionality
    $(document).on('click', '.delete-comment', function(e) {
        e.preventDefault();
        const link = $(this);
        const commentId = link.data('comment-id');
        const commentElement = link.closest('.comment-item');
        const commentsCountSpan = link.closest('.post-detail-card').find('.comments-count');


        if (confirm('Are you sure you want to delete this comment?')) {
            $.ajax({
                url: `/comment/${commentId}/delete/`,
                method: 'POST',
                success: function(data) {
                    if (data.success) {
                        commentElement.fadeOut(300, function() { $(this).remove(); });
                        if(commentsCountSpan.length) {
                           commentsCountSpan.text(data.comments_count);
                        }
                    } else {
                        alert('Error deleting comment.');
                    }
                },
                error: function() {
                    alert('An error occurred while deleting the comment.');
                }
            });
        }
    });

    // Save post functionality (New Flow)
    let currentPostId;

    $(document).on('click', '.save-post-btn', function() {
        const button = $(this);
        currentPostId = button.data('post-id');
        const isSaved = button.data('is-saved') === true || button.data('is-saved') === 'true';

        if (isSaved) {
            // If already saved, unsave it immediately
            $.ajax({
                url: `/api/post/${currentPostId}/unsave/`,
                method: 'POST',
                success: function() {
                    const icon = button.find('i');
                    icon.removeClass('fas').addClass('far');
                    button.data('is-saved', false);
                },
                error: function() {
                    alert('Error unsaving post.');
                }
            });
        } else {
            // If not saved, open the modal to select collections
            const modal = $('#saveToCollectionModal');
            const collectionsList = modal.find('#collections-list');
            collectionsList.empty();

            $.ajax({
                url: `/api/post/${currentPostId}/collections/`,
                method: 'GET',
                success: function(data) {
                    data.collections.forEach(function(collection) {
                        collectionsList.append(`
                            <div class="form-check">
                                <input class="form-check-input" type="checkbox" value="${collection.id}" id="collection-${collection.id}" ${collection.is_saved ? 'checked' : ''}>
                                <label class="form-check-label" for="collection-${collection.id}">
                                    ${collection.name}
                                </label>
                            </div>
                        `);
                    });
                    modal.modal('show');
                }
            });
        }
    });

    // Save button inside the modal
    $('#save-selected-collections-btn').on('click', function() {
        const selectedCollectionIds = $('#collections-list .form-check-input:checked').map(function() {
            return $(this).val();
        }).get();

        $.ajax({
            url: `/api/post/${currentPostId}/save/`,
            method: 'POST',
            data: {
                'collection_ids[]': selectedCollectionIds
            },
            success: function() {
                const button = $(`.save-post-btn[data-post-id="${currentPostId}"]`);
                const icon = button.find('i');
                if (selectedCollectionIds.length > 0) {
                    icon.removeClass('far').addClass('fas');
                    button.data('is-saved', true);
                } else {
                    icon.removeClass('fas').addClass('far');
                    button.data('is-saved', false);
                }
                $('#saveToCollectionModal').modal('hide');
            },
            error: function() {
                alert('Error saving post.');
            }
        });
    });

    // Create new collection from the modal
    $('#create-new-collection-btn').on('click', function() {
        $('#createCollectionModal').modal('show');
    });

    $('#save-collection-and-post-btn').on('click', function() {
        const collectionName = $('#newCollectionNameInput').val();
        if (collectionName && currentPostId) {
            $.ajax({
                url: '/api/collections/create/', // This should be the endpoint that creates a collection and saves the post
                method: 'POST',
                data: {
                    collection_name: collectionName,
                    post_id: currentPostId
                },
                success: function(data) {
                    if (data.status === 'success') {
                        // Add the new collection to the list in the first modal
                        const collectionsList = $('#collections-list');
                        collectionsList.append(`
                            <div class="form-check">
                                <input class="form-check-input" type="checkbox" value="${data.collection_id}" id="collection-${data.collection_id}" checked>
                                <label class="form-check-label" for="collection-${data.collection_id}">
                                    ${data.collection_name}
                                </label>
                            </div>
                        `);
                        // Close the create collection modal
                        $('#createCollectionModal').modal('hide');
                        // Clear the input
                        $('#newCollectionNameInput').val('');
                    }
                },
                error: function() {
                    alert('Error creating collection.');
                }
            });
        }
    });

    $('#saveCollectionBtn').on('click', function() {
        const collectionName = $('#collectionNameInput').val();
        if (collectionName) {
            $.ajax({
                url: '/api/collection/create/',
                method: 'POST',
                data: {
                    collection_name: collectionName
                },
                success: function(data) {
                    if (data.status === 'success') {
                        // Add new tab
                        $('#collectionsTab').append(`
                            <li class="nav-item" role="presentation">
                                <button class="nav-link" id="collection-tab-${data.collection_id}" data-bs-toggle="tab" data-bs-target="#collection-pane-${data.collection_id}" type="button" role="tab" aria-controls="collection-pane-${data.collection_id}" aria-selected="false">
                                    ${data.collection_name}
                                </button>
                            </li>
                        `);
                        // Add new tab pane
                        $('#collectionsTabContent').append(`
                            <div class="tab-pane fade" id="collection-pane-${data.collection_id}" role="tabpanel" aria-labelledby="collection-tab-${data.collection_id}">
                                <div class="d-flex justify-content-end gap-2 mt-3 mb-3">
                                    <button class="btn btn-outline-secondary btn-sm rename-collection-btn" data-collection-id="${data.collection_id}" data-collection-name="${data.collection_name}">Rename</button>
                                    <button class="btn btn-outline-danger btn-sm delete-collection-btn" data-collection-id="${data.collection_id}">Delete</button>
                                </div>
                                <div class="row">
                                    <p>No posts in this collection yet.</p>
                                </div>
                            </div>
                        `);
                        // Activate the new tab
                        $(`#collection-tab-${data.collection_id}`).tab('show');
                        // Clear input and hide modal
                        $('#collectionNameInput').val('');
                        $('#createCollectionModal').modal('hide');
                    }
                },
                error: function() {
                    alert('Error creating collection.');
                }
            });
        }
    });

    // Saved posts page functionality
    $(document).on('click', '.rename-collection-btn', function() {
        const button = $(this);
        const collectionId = button.data('collection-id');
        const currentName = button.data('collection-name');
        const newName = prompt('Enter new collection name:', currentName);

        if (newName && newName !== currentName) {
            $.ajax({
                url: `/api/collection/${collectionId}/rename/`,
                method: 'POST',
                data: { new_name: newName },
                success: function(data) {
                    if (data.status === 'success') {
                        $(`#collection-tab-${collectionId}`).text(data.new_name);
                        button.data('collection-name', data.new_name);
                    }
                }
            });
        }
    });

    $(document).on('click', '.delete-collection-btn', function() {
        const button = $(this);
        const collectionId = button.data('collection-id');

        if (confirm('Are you sure you want to delete this collection?')) {
            $.ajax({
                url: `/api/collection/${collectionId}/delete/`,
                method: 'POST',
                success: function(data) {
                    if (data.status === 'success') {
                        $(`#collection-tab-${collectionId}`).remove();
                        $(`#collection-pane-${collectionId}`).remove();
                        // Activate the first tab
                        $('#collectionsTab button:first').tab('show');
                    }
                }
            });
        }
    });

    $(document).on('click', '.remove-from-collection-btn', function() {
        const button = $(this);
        const postId = button.data('post-id');
        const collectionId = button.data('collection-id');

        $.ajax({
            url: `/api/post/${postId}/unsave_from_collection/${collectionId}/`,
            method: 'POST',
            success: function(data) {
                if (data.status === 'success') {
                    button.closest('.post-in-collection').fadeOut(300, function() { $(this).remove(); });
                }
            }
        });
    });

    let stories = [];
    let seenStoryIds = new Set();
    let currentStoryIndex = 0;
    let currentStoryUserId;
    const storyModalEl = document.getElementById('story-viewer-modal');
    let storyModal; // Declare storyModal here

    // Initialize storyModal only if the element exists
    if (storyModalEl) {
        storyModal = new bootstrap.Modal(storyModalEl);
    }

    // Stop the plus icon from triggering the story viewer
    $(document).on('click', '.add-story-plus-icon', function(e) {
        e.stopPropagation();
    });

    $(document).on('click', '.story-trigger', function(e) {
        const trigger = $(this);
        const hasStories = trigger.data('has-stories');

        if (String(hasStories).toLowerCase() === 'false') {
            return; // Let the default link behavior proceed
        }

        e.preventDefault();

        const userId = trigger.data('user-id');
        currentStoryUserId = userId;
        if (!userId) return;

        $.ajax({
            url: `/story/${userId}/`,
            method: 'GET',
            success: function(data) {
                if (data.stories && data.stories.length > 0) {
                    stories = data.stories;
                    seenStoryIds = new Set(data.seen_story_ids || []);
                    currentStoryIndex = stories.findIndex(story => !story.is_seen);
                    if (currentStoryIndex === -1) {
                        currentStoryIndex = 0;
                    }
                    setupProgressBars();
                    storyModal.show();
                }
            },
            error: function() {
                alert('Error fetching stories.');
            }
        });
    });

    storyModalEl.addEventListener('shown.bs.modal', () => {
        displayStory();
    });

    storyModalEl.addEventListener('hidden.bs.modal', () => {
        const storyTrigger = $(`.story-trigger[data-user-id="${currentStoryUserId}"]`);
        const storyRing = storyTrigger.find('.story-ring');
        if (storyRing.length > 0) {
            const allStoriesNowSeen = stories.every(story => seenStoryIds.has(story.id));
            if (allStoriesNowSeen) {
                storyRing.addClass('seen').removeClass('partially-seen');
            } else if (seenStoryIds.size > 0) {
                storyRing.addClass('partially-seen').removeClass('seen');
            } else {
                storyRing.removeClass('seen partially-seen');
            }
        }
    });

    function setupProgressBars() {
        const progressBarsContainer = $('#story-progress-bars');
        progressBarsContainer.empty();
        stories.forEach(() => {
            progressBarsContainer.append('<div class="progress-bar-container"><div class="progress-bar-fill"></div></div>');
        });
    }

    function displayStory() {
        const story = stories[currentStoryIndex];
        // ... (code to set up story content: image, video, user info, etc.) ...
        const storyImage = $('#story-image');
        const storyVideo = $('#story-video');
        const optionsBtn = $('#story-options-btn');
        const deleteBtn = $('#delete-story-btn');
        const userLink = $('#story-user-link');
        const userAvatar = $('#story-user-avatar');
        const userUsername = $('#story-user-username');
        const viewersCount = $('#viewers-count');
        const toggleViewersBtn = $('#toggle-viewers-btn');
        const storyViewersList = $('#story-viewers-list');
        const viewersContainer = $('#story-viewers-container');

        const profileUrl = `/profiles/${story.user__username}/`;
        userAvatar.attr('src', story.user__profile__avatar);
        userUsername.text(story.user__username);
        userLink.attr('href', profileUrl);

        viewersContainer.hide();
        storyViewersList.empty();
        toggleViewersBtn.removeData('viewers');

        const fileUrl = story.file;
        if (fileUrl.endsWith('.mp4') || fileUrl.endsWith('.webm')) {
            storyImage.hide();
            storyVideo.attr('src', fileUrl).show();
        } else {
            storyVideo.hide();
            storyImage.attr('src', fileUrl).show();
        }

        if (story.is_owner) {
            optionsBtn.show();
            deleteBtn.data('story-id', story.id);
            toggleViewersBtn.show();
            $.ajax({
                url: `/story/${story.id}/viewers/`,
                method: 'GET',
                success: function(data) {
                    viewersCount.text(`${data.viewers.length} views`);
                    toggleViewersBtn.data('viewers', data.viewers);
                }
            });
        } else {
            optionsBtn.hide();
            toggleViewersBtn.hide();
        }

        updateProgressBars();

        if (!story.is_owner) {
            seenStoryIds.add(story.id);
            $.ajax({
                url: `/story/record_view/${story.id}/`,
                method: 'POST'
            });
        }
    }

    function updateProgressBars() {
        const progressBars = $('.progress-bar-fill');
        progressBars.removeClass('running seen').css('animation', 'none');
        progressBars.off('animationend');

        for (let i = 0; i < currentStoryIndex; i++) {
            progressBars.eq(i).addClass('seen');
        }

        const currentBar = progressBars.eq(currentStoryIndex);
        if (currentBar.length) {
            setTimeout(() => {
                currentBar.addClass('running').css('animation', 'progressBarFillAnimation 5s linear forwards');
                currentBar.one('animationend', nextStory);
            }, 10);
        }
    }

    function nextStory() {
        // Stop listening to the animationend event to prevent multiple triggers
        $('.progress-bar-fill.running').off('animationend');

        if (currentStoryIndex < stories.length - 1) {
            currentStoryIndex++;
            displayStory();
        } else {
            // This was the last story
            storyModal.hide();
        }
    }

    function prevStory() {
        if (currentStoryIndex > 0) {
            currentStoryIndex--;
            displayStory();
        }
    }

    function pauseStory() {
        $('.progress-bar-fill.running').css('animation-play-state', 'paused');
    }

    function resumeStory() {
        $('.progress-bar-fill.running').css('animation-play-state', 'running');
    }

    $(document).on('click', '#story-next', nextStory);
    $(document).on('click', '#story-prev', prevStory);

    $(document).on('mousedown touchstart', '#story-viewer-modal .modal-body', function(e) {
        if ($(e.target).closest('#story-prev, #story-next, #story-viewers-container').length > 0) {
            return;
        }
        e.preventDefault();
        pauseStory();
    });

    $(document).on('mouseup touchend', '#story-viewer-modal .modal-body', function(e) {
        if ($(e.target).closest('#story-prev, #story-next, #story-viewers-container').length > 0) {
            return;
        }
        e.preventDefault();
        resumeStory();
    });

    $(document).on('click', '#delete-story-btn', function() {
        const storyId = $(this).data('story-id');
        if (confirm('Are you sure you want to delete this story?')) {
            $.ajax({
                url: `/story/${storyId}/delete/`,
                method: 'POST',
                success: function(data) {
                    if (data.success) {
                        storyModal.hide();
                        window.location.reload();
                    }
                }
            });
        }
    });

    $(document).on('click', '#toggle-viewers-btn', function(e) {
        e.preventDefault();
        const viewersContainer = $('#story-viewers-container');
        const viewersList = $('#story-viewers-list');
        const viewers = $(this).data('viewers');

        if (viewersContainer.is(':hidden')) {
            viewersList.empty();
            if (viewers && viewers.length > 0) {
                viewers.forEach(viewer => {
                    viewersList.append(`
                        <div class="list-group-item bg-transparent text-white d-flex align-items-center border-0">
                            <img src="${viewer.avatar}" class="rounded-circle me-3" style="width: 40px; height: 40px; object-fit: cover;">
                            <strong>${viewer.username}</strong>
                        </div>
                    `);
                });
            } else {
                viewersList.append('<div class="list-group-item bg-transparent text-white border-0">No views yet.</div>');
            }
        }
        viewersContainer.slideToggle();
    });

    
});