"""Hello world MASPY: confirma que a instalação funciona.

Uso:  python exemplos/hello_maspy.py
Esperado: o Comparador imprime "recebi de AgentePrazo_1: ..." e o programa termina.
"""
from maspy import Admin, Agent, Any, Belief, Goal, gain, pl, tell


class AgentePrazo(Agent):
    @pl(gain, Goal("enviar"))
    def enviar(self, src):
        resultado = ("Vara de Violência Doméstica de Curitiba", 5.4, 15486, "no_prazo")
        self.print(f"enviando resultado_prazo {resultado}")
        self.send("Comparador", tell, Belief("resultado_prazo", resultado))
        self.stop_cycle()


class Comparador(Agent):
    # 4 valores na tupla -> 4 "Any" no padrão
    @pl(gain, Belief("resultado_prazo", (Any, Any, Any, Any)))
    def receber(self, src, resultado):
        vara, horas, codigo, status = resultado
        self.print(f"recebi de {src}: vara={vara}, horas={horas}, codigo={codigo}, status={status}")
        self.stop_cycle()


if __name__ == "__main__":
    AgentePrazo(goals=Goal("enviar"))
    Comparador()
    Admin().start_system()
