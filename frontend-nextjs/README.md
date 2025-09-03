# AI Log Analyzer - Next.js Frontend

A modern, responsive frontend for the AI Log Analyzer application built with Next.js, TypeScript, and Tailwind CSS.

## Features

- 🔐 **Multi-tenant Authentication** - Secure user registration and login
- 📁 **File Upload** - Drag-and-drop log file upload with preview
- 💬 **AI Chat Interface** - Real-time streaming chat with your personal AI assistant
- 📊 **Advanced Analytics** - Comprehensive log analysis with charts and metrics
- 📋 **Data Visualization** - Interactive tables and export capabilities
- 📖 **Chat History** - Complete conversation history with export options
- 📈 **Statistics Dashboard** - User activity and system statistics
- 🎨 **Modern UI** - Beautiful, responsive design with Tailwind CSS
- ⚡ **Real-time Updates** - Live streaming responses and data updates

## Tech Stack

- **Framework**: Next.js 14 with App Router
- **Language**: TypeScript
- **Styling**: Tailwind CSS
- **State Management**: Zustand
- **Charts**: Recharts
- **Forms**: React Hook Form with Zod validation
- **HTTP Client**: Axios
- **Icons**: Lucide React
- **Notifications**: React Hot Toast

## Getting Started

### Prerequisites

- Node.js 18+ 
- npm or yarn
- Backend server running (see main project README)

### Installation

1. Navigate to the frontend directory:
```bash
cd frontend-nextjs
```

2. Install dependencies:
```bash
npm install
# or
yarn install
```

3. Create environment variables:
```bash
# Create .env.local file
NEXT_PUBLIC_BACKEND_URL=http://localhost:8000
```

4. Start the development server:
```bash
npm run dev
# or
yarn dev
```

5. Open [http://localhost:3000](http://localhost:3000) in your browser.

## Project Structure

```
frontend-nextjs/
├── app/                    # Next.js App Router
│   ├── globals.css        # Global styles
│   ├── layout.tsx         # Root layout
│   └── page.tsx           # Main page
├── components/            # React components
│   ├── auth/             # Authentication components
│   └── dashboard/        # Dashboard components
├── lib/                  # Utilities and services
│   ├── api.ts           # API service
│   ├── store.ts         # Zustand store
│   └── utils.ts         # Utility functions
├── types/               # TypeScript type definitions
└── public/              # Static assets
```

## Key Components

### Authentication (`components/auth/`)
- `AuthForm.tsx` - Login and registration forms with validation

### Dashboard (`components/dashboard/`)
- `Sidebar.tsx` - Navigation sidebar with user info and quick actions
- `UploadAndChat.tsx` - File upload and chat interface
- `Analysis.tsx` - Analytics dashboard with charts and data tables
- `History.tsx` - Chat history management and export
- `Statistics.tsx` - User statistics and activity charts

### Services (`lib/`)
- `api.ts` - API service for backend communication
- `store.ts` - Zustand store for state management
- `utils.ts` - Utility functions for formatting and data processing

## API Integration

The frontend communicates with the FastAPI backend through the following endpoints:

- **Authentication**: `/auth/login`, `/auth/register`
- **File Upload**: `/upload-log`
- **Chat**: `/chat-stream` (Server-Sent Events)
- **Analysis**: `/analysis/summary`, `/analysis/charts`, `/analysis/detailed`
- **Statistics**: `/stats`, `/available-dates`
- **RAG**: `/rag/stats`, `/rag/add-knowledge`

## Features in Detail

### 🔐 Multi-tenant Authentication
- Secure user registration and login
- JWT token-based authentication
- User isolation and data privacy
- Organization-based workspace separation

### 📁 File Upload
- Drag-and-drop interface
- File preview functionality
- Progress tracking
- Multiple file format support (.log, .txt, .json, etc.)

### 💬 AI Chat Interface
- Real-time streaming responses
- Message history persistence
- Context-aware conversations
- Confidence scoring
- Cancel/stop functionality

### 📊 Analytics Dashboard
- Interactive charts (Pie, Line, Bar)
- Severity distribution analysis
- Hourly activity patterns
- Error summary tables
- Export capabilities (CSV, JSON)

### 📖 Chat History
- Complete conversation history
- Expandable message details
- Export options (Text, JSON)
- Statistics and metrics
- Clear history functionality

### 📈 Statistics
- User activity overview
- File upload statistics
- Analysis metrics
- Activity timeline charts
- Daily patterns visualization

## Styling

The application uses Tailwind CSS for styling with a custom design system:

- **Primary Colors**: Blue palette for main actions
- **Secondary Colors**: Gray palette for neutral elements
- **Status Colors**: Red (errors), Yellow (warnings), Green (success)
- **Responsive Design**: Mobile-first approach
- **Dark Mode Ready**: CSS variables for theme switching

## State Management

Zustand is used for state management with the following stores:

- **Authentication State**: User info, tokens, tenant data
- **Chat State**: Messages, streaming status, processing locks
- **Data State**: Available dates, current selections, upload stats
- **UI State**: Active tabs, loading states, backend connection

## Development

### Available Scripts

```bash
npm run dev          # Start development server
npm run build        # Build for production
npm run start        # Start production server
npm run lint         # Run ESLint
```

### Code Quality

- TypeScript for type safety
- ESLint for code linting
- Prettier for code formatting
- Husky for git hooks (optional)

### Environment Variables

```env
NEXT_PUBLIC_BACKEND_URL=http://localhost:8000
```

## Deployment

### Vercel (Recommended)

1. Push code to GitHub
2. Connect repository to Vercel
3. Set environment variables
4. Deploy automatically

### Other Platforms

The app can be deployed to any platform that supports Next.js:

- Netlify
- Railway
- DigitalOcean App Platform
- AWS Amplify

## Browser Support

- Chrome 90+
- Firefox 88+
- Safari 14+
- Edge 90+

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## License

This project is part of the AI Log Analyzer application. See the main project README for license information.

## Support

For support and questions:
- Check the main project documentation
- Open an issue on GitHub
- Review the backend API documentation 