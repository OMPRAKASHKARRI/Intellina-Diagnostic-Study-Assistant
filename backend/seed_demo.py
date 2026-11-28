"""Create tables, the demo user (student@demo.com / demo123) and sample Physics documents.

Run from the backend folder:  python seed_demo.py
The sample documents are ordinary uploads that go through the real ingestion pipeline.
No quiz attempts or analytics are fabricated - take quizzes in the app to generate real data.
"""
import auth
import ingestion
from database import Base, SessionLocal, engine
from main import ensure_demo_user
from models import Document, User

SYLLABUS = """Subject: Physics
Chapter 1: Thermodynamics
  - First Law of Thermodynamics
  - Heat Engines
  - Adiabatic Processes
Chapter 2: Laws of Motion
  - Newton's Second Law
  - Friction
  - Circular Motion
Chapter 3: Electrostatics
  - Coulomb's Law
  - Electric Field
  - Gauss's Law
"""

NOTES = """Thermodynamics

The First Law of Thermodynamics is a statement of conservation of energy for thermal systems. It states that the change in internal energy of a system equals the heat added to the system minus the work done by the system. Heat added to a gas can either raise its internal energy or be used by the gas to perform work on its surroundings. In an isothermal process the temperature stays constant, so the internal energy of an ideal gas does not change and all heat absorbed is converted into work. In an isochoric process the volume is fixed, so no work is done and all heat goes into changing the internal energy.
\f
Heat Engines

A heat engine is a device that converts heat into useful mechanical work by operating in a cycle between a hot reservoir and a cold reservoir. The engine absorbs heat from the hot reservoir, converts part of it into work, and rejects the remaining heat to the cold reservoir. The efficiency of a heat engine is the ratio of the work output to the heat absorbed from the hot reservoir. The Carnot engine is an ideal reversible engine and its efficiency depends only on the temperatures of the two reservoirs. No real engine can be more efficient than a Carnot engine working between the same two temperatures.

Adiabatic Processes

An adiabatic process is a thermodynamic process in which no heat is exchanged between the system and its surroundings. During an adiabatic expansion the gas does work at the expense of its internal energy, so its temperature falls. During an adiabatic compression the surroundings do work on the gas, so its temperature rises. For an ideal gas the pressure and volume in an adiabatic process are related by the equation PV raised to gamma equals a constant, where gamma is the ratio of the specific heats.
\f
Laws of Motion

Newton's Second Law states that the net force acting on an object equals the product of its mass and its acceleration. The acceleration of an object is directly proportional to the net force and inversely proportional to its mass. The direction of the acceleration is the same as the direction of the net force. A force of one newton gives a mass of one kilogram an acceleration of one metre per second squared.

Friction

Friction is the force that opposes the relative motion between two surfaces in contact. Static friction acts when the surfaces are at rest relative to each other and it can increase up to a maximum value. Kinetic friction acts when the surfaces slide over each other and it is usually smaller than the maximum static friction. The magnitude of the friction force is proportional to the normal force through the coefficient of friction.
\f
Circular Motion

An object moving in a circle at constant speed is continuously accelerating because the direction of its velocity keeps changing. This acceleration is called centripetal acceleration and it points toward the centre of the circle. The centripetal force needed to keep a mass in circular motion equals the mass times the square of the speed divided by the radius.

Electrostatics

Coulomb's Law states that the electrostatic force between two point charges is directly proportional to the product of the charges and inversely proportional to the square of the distance between them. Like charges repel each other while unlike charges attract each other. The force acts along the straight line joining the two charges.
\f
Electric Field

The electric field at a point is the force experienced per unit positive test charge placed at that point. Electric field lines start on positive charges and end on negative charges. The field is stronger where the field lines are closer together. Inside a conductor in electrostatic equilibrium the electric field is zero.

Gauss's Law

Gauss's Law states that the total electric flux through a closed surface equals the net charge enclosed by the surface divided by the permittivity of free space. The law is especially useful for finding the electric field of charge distributions that have spherical, cylindrical or planar symmetry. The flux through a closed surface does not depend on charges lying outside the surface.
"""

PAPER = """Physics Examination 2023

1. State the First Law of Thermodynamics and explain it for an isothermal process. [4 marks]
2. A heat engine absorbs heat from a hot reservoir. Derive an expression for the efficiency of a Carnot heat engine. [5 marks]
3. Explain what is meant by an adiabatic process and write the relation between pressure and volume. [3 marks]
4. State Newton's Second Law and use it to define the newton. [3 marks]
5. Distinguish between static friction and kinetic friction. [3 marks]
6. Derive the expression for centripetal force in circular motion. [4 marks]
7. State Coulomb's Law and write it in vector form. [3 marks]
8. Define the electric field and draw the field lines for a positive point charge. [3 marks]
9. State Gauss's Law and apply it to find the electric field of a charged sphere. [5 marks]
10. Calculate the work done by a gas in an adiabatic expansion for the First Law of Thermodynamics. [4 marks]
11. Define the refractive index of a medium. [2 marks]
12. Explain how a heat engine rejects heat to the cold reservoir. [3 marks]
"""


def main():
    import models  # noqa: F401
    Base.metadata.create_all(bind=engine)
    ensure_demo_user()
    with SessionLocal() as db:
        user = db.query(User).filter(User.email == "student@demo.com").one()
        if db.query(Document).filter(Document.user_id == user.id).count():
            print("Demo documents already present - nothing to do.")
            return
        for name, text, kind in (("Physics_Syllabus.txt", SYLLABUS, "syllabus"),
                                 ("Physics_Notes.txt", NOTES, "study_material"),
                                 ("Physics_Past_Paper_2023.txt", PAPER, "past_paper")):
            r = ingestion.ingest_file(db, user.id, name, text.encode(), kind)
            print(f"  ingested {name}: {r['document'].chunk_count} chunks", {k: v for k, v in r.items() if k != 'document'})
    print("Demo user ready: student@demo.com / demo123")


if __name__ == "__main__":
    main()
