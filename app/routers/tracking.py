from fastapi import APIRouter

from app.schemas.tracking import CourseTracking
from app.services.tracking import build_course_tracking

router = APIRouter(prefix="/tracking", tags=["tracking"])


@router.get(
    "/course/{course_id}",
    response_model=CourseTracking,
    summary="Tracking das atividades de uma disciplina",
    responses={502: {"description": "Erro ao consultar o Moodle"}},
)
async def course_tracking(course_id: int):
    """
    Histórico de tarefas e provas de cada aluno matriculado na disciplina.

    Status de cada atividade:
    - **submitted**: entregou a tarefa / finalizou a prova
    - **late**: entregou depois do prazo
    - **in_progress**: prova iniciada e ainda não finalizada
    - **pending**: sem entrega, ainda dentro do prazo (ou sem prazo)
    - **missing**: sem entrega e prazo vencido

    `last_access` vem vazio quando o aluno nunca acessou o Moodle.
    """
    return await build_course_tracking(course_id)