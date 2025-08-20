# Pet Care Management System

A comprehensive Flask-based web application for managing pet health, vaccinations, water intake tracking, and AI-powered health analysis.

## Features

- **User Authentication**: Secure login and registration system
- **Pet Management**: Add, edit, and manage multiple pets
- **Health Tracking**: Monitor vaccinations, water intake, and health metrics
- **AI Analysis**: Bark analysis and health assessment using AI
- **Image Gallery**: Store and view pet photos with health insights
- **Admin Dashboard**: Comprehensive system overview for administrators
- **Responsive Design**: Modern UI with animations and mobile-friendly interface

## Project Structure

```
├── app.py                      # Main Flask application with all routes
├── requirements.txt            # Python dependencies
├── .env                       # Environment variables
├── README.md                  # This documentation
├── pet_care.db               # SQLite database (auto-created)
├── static/
│   └── uploads/              # User uploaded images
└── templates/
    ├── login.html            # Login page with animations
    ├── register.html         # Registration page
    ├── user_dashboard.html   # User dashboard with pet management
    ├── admin_dashboard.html  # Admin system overview
    ├── gallery.html          # Image gallery with AI results
    ├── health_reminders.html # Health reminder management
    └── water_intake.html     # Water tracking interface
```

## Installation

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd pet-care-management
   ```

2. **Create virtual environment**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Set up environment variables**
   Create a `.env` file with the following variables:
   ```
   FLASK_APP=app.py
   FLASK_ENV=development
   SECRET_KEY=your-secret-key-here
   DATABASE_URL=sqlite:///pet_care.db
   UPLOAD_FOLDER=static/uploads
   MAX_CONTENT_LENGTH=16777216
   ```

5. **Initialize the database**
   ```bash
   python app.py
   ```

6. **Run the application**
   ```bash
   flask run
   ```

## Usage

1. **Registration**: Create a new account with email and password
2. **Login**: Access your personalized dashboard
3. **Add Pets**: Register your pets with basic information
4. **Health Tracking**: Monitor vaccinations, water intake, and health metrics
5. **AI Analysis**: Upload pet photos for health assessment
6. **Admin Access**: Use admin credentials for system management

## Database Schema

The application uses SQLite with the following main tables:
- `users`: User account information
- `pets`: Pet details and health records
- `vaccinations`: Vaccination schedules and history
- `water_intake`: Daily water consumption tracking
- `health_records`: General health observations

## Technologies Used

- **Backend**: Flask (Python)
- **Database**: SQLite
- **Frontend**: HTML5, CSS3, JavaScript
- **AI Integration**: Bark analysis and health assessment
- **File Upload**: Image processing and storage
- **Security**: Password hashing, session management

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Test thoroughly
5. Submit a pull request

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Support

For support and questions, please open an issue in the repository or contact the development team. 