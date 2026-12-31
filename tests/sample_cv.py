from app.schemas.cv_schema import CVExtraction

cv_data = CVExtraction(
    full_name="Hamza Bhatti",

    email="hamza@example.com",

    phone="+92 300 1234567",

    education=[
        {
            "degree": "BS Computer Science"
        }
    ],

    work_experience=[
        {
            "description": (
                "Worked on Python-based AI applications."
            )
        }
    ],

    technical_skills=[
        "Python",
        "NLP",
        "Machine Learning",
        "SQL"
    ],

    projects=[
        {
            "name": "NLP-based text classification system",
            "description": (
                "Developed an NLP-based text classification system."
            ),
            "technologies": ["Python", "NLP"]
        }
    ]
)