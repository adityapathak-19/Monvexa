# Monvexa — Personal Expense Tracker

A full-stack personal finance management application built with **Python Flask** and **Supabase**. Monvexa helps users manage expenses, track income, monitor monthly budgets, and understand their financial activity through an interactive dashboard.

🌐 **Live Demo:** https://monvexa-blue.vercel.app

📂 **GitHub Repository:** https://github.com/adityapathak-19/Monvexa

---

## ✨ Features

- **User Authentication** — Email/password registration and login.
- **Dashboard** — View financial summaries and spending insights.
- **Expense Management** — Add, edit, and delete expense records.
- **Income Tracking** — Maintain and manage income records.
- **Budget Management** — Create and update monthly category budgets.
- **Spending Visualization** — Explore spending patterns through a category doughnut chart.
- **Cloud Database** — Store financial records using Supabase.
- **User Data Isolation** — Supabase Row Level Security (RLS) protects user-specific records.

---

## 🛠️ Tech Stack

| Technology | Purpose |
|---|---|
| Python | Backend programming |
| Flask | Web application framework |
| Supabase | Database and authentication |
| PostgreSQL | Relational database |
| HTML | Page structure |
| CSS | Styling and responsive design |
| JavaScript | Frontend interactions |
| Vercel | Cloud deployment |
| Git & GitHub | Version control |

---


## 📸 Screenshots

### Dashboard
![Monvexa Dashboard](screenshots/dashboard.png)

### Expense Management
![Monvexa Expenses](screenshots/expenses.png)

### Income Tracking
![Monvexa Income](screenshots/income.png)

### Budget Management
![Monvexa Budgets](screenshots/budgets.png)

---

## 🚀 Getting Started

Follow these instructions to run Monvexa locally.

### Prerequisites

- Python 3.10 or later
- Git
- A Supabase account

### 1. Clone the Repository

```bash
git clone https://github.com/adityapathak-19/Monvexa.git
cd Monvexa
```

### 2. Create a Virtual Environment

```bash
python -m venv venv
```

Activate it on Windows:

```powershell
.\venv\Scripts\Activate.ps1
```

On macOS/Linux:

```bash
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Supabase

1. Create a project at [Supabase](https://supabase.com).
2. Open the SQL Editor.
3. Execute the SQL commands from `schema.sql`.
4. Configure email/password authentication under Authentication.
5. Copy your Supabase Project URL and Publishable Key (or legacy anon key).

### 5. Configure Environment Variables

Create a `.env` file in the project root using `.env.example` as a template.

Add your configuration:

```env
SUPABASE_URL=your_supabase_project_url
SUPABASE_ANON_KEY=your_supabase_publishable_or_anon_key
FLASK_SECRET_KEY=your_long_random_secret
FLASK_DEBUG=1
```

**Important:** Never commit your `.env` file or expose your Supabase secret/service-role key.

### 6. Run the Application

```bash
python app.py
```

Open your browser and visit:

http://127.0.0.1:5000

Create an account and start managing your finances.

---

## ☁️ Deployment

Monvexa is deployed using **Vercel**, with its source code maintained on GitHub and its backend services powered by Supabase.

**Live Application:** https://monvexa-blue.vercel.app

Required environment variables:

- `SUPABASE_URL`
- `SUPABASE_ANON_KEY`
- `FLASK_SECRET_KEY`

Configure these securely in your hosting platform. Never expose private credentials in source code.

---

## 🔐 Security

- Supabase Row Level Security (RLS) restricts access to user-specific financial records.
- Authentication is handled through Supabase Auth.
- The application uses the signed-in user's access token for database operations.
- Environment variables protect configuration and secret values.
- The Supabase service-role key should never be exposed to the client or committed to GitHub.

---

## 📁 Project Structure

```text
Monvexa/
│
├── app.py
├── requirements.txt
├── schema.sql
├── .env.example
├── .gitignore
│
├── screenshots
│   ├── dashboard.png
│   ├── expenses.png
│   ├── income.png
│   └── budgets.png
│
├── static/
│   └── style.css
│
└── templates/
    ├── base.html
    ├── dashboard.html
    ├── expenses.html
    ├── income.html
    ├── budgets.html
    ├── login.html
    └── signup.html
```

---

## 🎯 Project Objective

Monvexa was developed as a practical full-stack web development project to explore backend development, database integration, authentication, CRUD operations, cloud deployment, and secure user-specific data management.

---

## 👨‍💻 Contributors

- **Aadishi Sinha** — [GitHub](https://github.com/Aadishi16)
- **Aditya Raj Pathak** — [GitHub](https://github.com/adityapathak-19)
---

## 📄 License

This project is available for educational and learning purposes.