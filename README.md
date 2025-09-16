# SocialSnap

SocialSnap is a social media application built with Django. It allows users to connect with friends, share posts, and chat in real-time.

## Features

*   **User Authentication:** Sign up, log in, and log out.
*   **Profiles:** Create and customize your profile, follow and unfollow other users.
*   **Posts:** Create, view, and interact with posts.
*   **Real-time Chat:** Chat with other users instantly.
*   **Notifications:** Receive notifications for likes, comments, and follows.

## Installation

1.  **Clone the repository:**
    ```bash
    git clone https://github.com/your-username/socialsnap-project.git
    cd socialsnap-project
    ```

2.  **Create a virtual environment and activate it:**
    ```bash
    python -m venv venv
    venv\Scripts\activate
    ```

3.  **Install the dependencies:**
    ```bash
    pip install -r requirements.txt
    ```

4.  **Run the database migrations:**
    ```bash
    python manage.py migrate
    ```

5.  **Run the development server:**
    ```bash
    python manage.py runserver
    ```

    The application will be available at `http://127.0.0.1:8000/`.

## Dependencies

*   [Django](https://www.djangoproject.com/)
*   [Django REST framework](https://www.django-rest-framework.org/)
*   [Channels](https://channels.readthedocs.io/en/latest/)
*   [Pillow](https://python-pillow.org/)
*   [social-auth-app-django](https://python-social-auth.readthedocs.io/en/latest/index.html)

## Project Structure

The project is organized into the following Django apps:

*   `accounts`: Handles user authentication and registration.
*   `profiles`: Manages user profiles, followers, and notifications.
*   `posts`: Manages posts, comments, and likes.
*   `chat`: Provides real-time chat functionality.

## Contributing

Contributions are welcome! Please feel free to submit a pull request or open an issue.
