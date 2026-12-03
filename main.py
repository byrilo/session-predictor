from gui.input_window import InputWindow

if __name__ == "__main__":
    from simulation.monte_carlo_new import calculate_session_probability


    def calculate(session_params_list):
        prob, exam_probs, figures = calculate_session_probability(session_params_list)
        return {"session_probability": prob,
                "exam_probabilities": exam_probs,
                "figures": figures}

    window = InputWindow(on_submit=calculate)
    window.run()