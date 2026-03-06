export const MOCK_USER = {
  id: 'user-1',
  name: 'Cesar Aguirre',
  email: 'cesar@example.com',
  password: 'password123',
}

export const MOCK_SCHOOLS = [
  'University of California, Davis',
  'University of California, Berkeley',
  'University of California, Los Angeles',
  'University of California, San Diego',
  'University of California, Santa Barbara',
  'California State University, Sacramento',
]

export const MOCK_MAJORS = [
  'Computer Science',
  'Communications',
  'Computer Engineering',
  'Electrical Engineering',
  'Mathematics',
  'Data Science',
  'Information Technology',
  'Software Engineering',
]

export const MOCK_COURSES = [
  { code: 'GEO 001', name: 'Geology', units: 4 },
  { code: 'GEO 101', name: 'Advanced Geology', units: 4 },
  { code: 'GEO 110', name: 'Geography', units: 3 },
  { code: 'GEO 120', name: 'Geomorphology', units: 4 },
  { code: 'ECS 010', name: 'Introduction to Programming', units: 4 },
  { code: 'ECS 020', name: 'Discrete Math', units: 4 },
  { code: 'ECS 036A', name: 'Programming & Problem Solving', units: 4 },
  { code: 'ECS 036B', name: 'Software Development', units: 4 },
  { code: 'ECS 036C', name: 'Data Structures', units: 4 },
  { code: 'ECS 050', name: 'Computer Organization', units: 4 },
  { code: 'ECS 060', name: 'Object-Oriented Programming', units: 4 },
  { code: 'ECS 122A', name: 'Algorithm Design & Analysis', units: 4 },
  { code: 'ECS 122B', name: 'Algorithm Design & Analysis II', units: 4 },
  { code: 'ECS 150', name: 'Operating Systems', units: 4 },
  { code: 'ECS 152A', name: 'Computer Networks', units: 4 },
  { code: 'ECS 165A', name: 'Database Systems', units: 4 },
  { code: 'ECS 171', name: 'Machine Learning', units: 4 },
  { code: 'ECS 175', name: 'Computer Graphics', units: 4 },
  { code: 'ECS 188', name: 'Ethics in an Age of Technology', units: 4 },
  { code: 'MAT 021A', name: 'Calculus I', units: 4 },
  { code: 'MAT 021B', name: 'Calculus II', units: 4 },
  { code: 'MAT 021C', name: 'Calculus III', units: 4 },
  { code: 'PHY 009A', name: 'Classical Physics', units: 4 },
  { code: 'CHE 002A', name: 'Chemistry', units: 5 },
  { code: 'STA 013', name: 'Elementary Statistics', units: 3 },
  { code: 'STA 141A', name: 'Data Analysis', units: 4 },
  { code: 'LIN 177', name: 'Computational Linguistics', units: 4 },
  { code: 'ECN 002A', name: 'Underwater Basket Weaving', units: 4 },
  { code: 'ECS 088', name: 'Ethics in Technology', units: 4 },
  { code: 'GE 001', name: 'General Education Class', units: 4 },
]

export const MOCK_TRANSCRIPT = {
  semesters: [
    {
      name: 'FALL 2025',
      courses: [
        { code: 'ECS 122B', name: 'Algorithm Design and Analysis', units: 4 },
        { code: 'ECS 171', name: 'Machine Learning', units: 4 },
        { code: 'ECS 150', name: 'Operating Systems', units: 4 },
        { code: 'ECN 002A', name: 'Underwater Basket Weaving', units: 4 },
      ],
    },
    {
      name: 'WINTER 2026',
      courses: [
        { code: 'ECS 088', name: 'Ethics in Technology', units: 4 },
        { code: 'LIN 177', name: 'Computational Linguistics', units: 4 },
        { code: 'STA 141A', name: 'Data Analysis', units: 4 },
        { code: 'CHE 002A', name: 'Chemistry', units: 5 },
      ],
    },
  ],
}

export const MOCK_SCHEDULE = {
  school: 'University of California, Davis',
  major: 'Computer Science',
  semesters: [
    {
      name: 'FALL 2026',
      courses: [
        { code: 'ECS 122A', name: 'Algorithm Design and Analysis', units: 4 },
        { code: 'ECS 171', name: 'Machine Learning', units: 4 },
        { code: 'ECS 150', name: 'Operating Systems', units: 4 },
        { code: 'ECN 002A', name: 'Underwater Basket Weaving', units: 4 },
      ],
    },
    {
      name: 'WINTER 2027',
      courses: [
        { code: 'ECS 020', name: 'Discrete Math', units: 4 },
        { code: 'GE 001', name: 'General Education Class', units: 4 },
      ],
    },
  ],
}

export const MOCK_PLANS = [
  {
    id: 'plan-1',
    school: 'University of California, Davis',
    major: 'Computer Science',
    unitsLeft: 24,
    schedule: {
      school: 'University of California, Davis',
      major: 'Computer Science',
      semesters: [
        {
          name: 'FALL 2026',
          courses: [
            { code: 'ECS 122A', name: 'Algorithm Design and Analysis', units: 4 },
            { code: 'ECS 150', name: 'Operating Systems', units: 4 },
            { code: 'ECS 165A', name: 'Database Systems', units: 4 },
            { code: 'MAT 021C', name: 'Calculus III', units: 4 },
          ],
        },
        {
          name: 'WINTER 2027',
          courses: [
            { code: 'ECS 020', name: 'Discrete Math', units: 4 },
            { code: 'GE 001', name: 'General Education Class', units: 4 },
          ],
        },
      ],
    },
  },
  {
    id: 'plan-2',
    school: 'University of California, Berkeley',
    major: 'Computer Science',
    unitsLeft: 24,
    schedule: {
      school: 'University of California, Berkeley',
      major: 'Computer Science',
      semesters: [
        {
          name: 'FALL 2026',
          courses: [
            { code: 'CS 161', name: 'Computer Security', units: 4 },
            { code: 'CS 162', name: 'Operating Systems', units: 4 },
          ],
        },
      ],
    },
  },
  {
    id: 'plan-3',
    school: 'University of California, Davis',
    major: 'Computer Science',
    unitsLeft: 24,
    schedule: null,
  },
  {
    id: 'plan-4',
    school: 'University of California, Berkeley',
    major: 'Computer Science',
    unitsLeft: 24,
    schedule: null,
  },
]
