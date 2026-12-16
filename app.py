import os
import sys
from flask import send_file
from flask_cors import CORS
from dotenv import load_dotenv

load_dotenv()


print("STEP 1: app.py starting", flush=True)

try:
    import atexit

    print("STEP 2: atexit imported", flush=True)

    from flask import (
        Flask,
        request,
        jsonify,
        render_template,
    )

    print("STEP 3: flask imported", flush=True)

    import mcp_client
    from trace_support import trace_http, observation, update

    print("STEP 4: mcp_client imported", flush=True)

    from tools.history import (
        initialize_database,
        get_recent_reviews,
        get_review,
    )
  

    from tools.exporter import (
        export_json,
        export_markdown,
    )

    print("STEP 6: exporter imported", flush=True)

    from tools.pdf_exporter import (
        export_pdf,
    )

    print("STEP 7: pdf exporter imported", flush=True)

    app = Flask(__name__)
    from tools.request_guard import validate_code, allowed_origins
    app.config['MAX_CONTENT_LENGTH'] = 2_000_000
    CORS(app, origins=allowed_origins(os.getenv('ALLOWED_ORIGINS', 'http://localhost:5173,http://127.0.0.1:5173,https://ai-engineering-reviewer.vercel.app')))
    @app.after_request
    def secure_response(response):
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Referrer-Policy'] = 'no-referrer'
        return response

    @app.errorhandler(413)
    def too_large(error):
        return jsonify({'type': 'error', 'message': 'Request too large.'}), 413

    @app.errorhandler(500)
    def internal_error(error):
        return jsonify({'type': 'error', 'message': 'Internal server error.'}), 500
    

    print("STEP 8: Flask app created", flush=True)

    initialize_database()

    print("STEP 9: database initialized", flush=True)

    print("STEP 10: starting MCP client...", flush=True)

    mcp_client.start()

    print("STEP 11: MCP client started", flush=True)

    atexit.register(mcp_client.stop)

    print("STEP 12: atexit registered", flush=True)

    # =================================================
    # HOME
    # =================================================

    @app.route("/health")
    def health():
        return jsonify({"status": "ok", "scope": "http_only"})

    @app.route("/")
    def home():
        return render_template("index.html")

    # =================================================
    # REVIEW
    # =================================================

    @app.route("/review", methods=["POST"])
    @trace_http("engineering_review")
    def review():

        try:
            code = validate_code(request.get_json(silent=True))
        except ValueError as exc:
            return jsonify({'type': 'error', 'message': str(exc)}), 400
        except OverflowError as exc:
            return jsonify({'type': 'error', 'message': str(exc)}), 413

        try:

            result = mcp_client.call_tool(
                "full_review",
                {
                    "code": code,
                },
            )

        except Exception as e:

            return jsonify(
                {
                    "type": "error",
                    "message": "Engineering review failed.",
                }
            ), 500

        if not isinstance(result, dict) or result.get("type") != "review":

            return jsonify(
                {
                    "type": "error",
                    "message": "Empty response from MCP.",
                }
            ), 500

        return jsonify(result)


        # =================================================
    # VERIFIED REFACTOR
    # =================================================

    from tools.refactor_validation import validate_refactor
    from tools.refactor_retry import retry_if_needed

    @app.route("/refactor", methods=["POST"])
    @trace_http("engineering_refactor")
    def refactor_code():

        try:
            code = validate_code(request.get_json(silent=True))
        except ValueError as exc:
            return jsonify({'type': 'error', 'message': str(exc)}), 400
        except OverflowError as exc:
            return jsonify({'type': 'error', 'message': str(exc)}), 413

        try:

            with observation("original_review"):
                original_review = mcp_client.call_tool("full_review", {"code": code})
            with observation("candidate_generation"):
                refactored_code = mcp_client.call_tool("generate_refactored_code", {"code": code})
            if isinstance(refactored_code, dict) and refactored_code.get('type') == 'generation_unavailable':
                reason = refactored_code.get('reason')
                if reason == 'quota_exhausted':
                    return jsonify({'type': 'error', 'message': 'Gemini API quota or rate limit reached. Try again later, after your quota resets.', 'reason': reason}), 429
                return jsonify({'type': 'error', 'message': 'Gemini generation unavailable. Try again later.', 'reason': 'generation_unavailable'}), 503
            if isinstance(refactored_code, dict) and refactored_code.get('type') == 'generated_code':
                refactored_code = refactored_code.get('code')
            if not isinstance(refactored_code, str) or not refactored_code.strip():
                raise ValueError("Missing generated code")
            with observation("candidate_review"):
                refactored_review = mcp_client.call_tool("full_review", {"code": refactored_code})
            with observation("static_validation") as span:
                validation = validate_refactor(code, refactored_code, original_review, refactored_review)
                update(span, output={"assessment": validation["status"]})
            if validation["status"] == "static_checks_failed":
                with observation("validation_feedback_regeneration") as span:
                    refactored_code, refactored_review, validation = retry_if_needed(mcp_client.call_tool, code, original_review, refactored_code, refactored_review, validation)
                    update(span, output={"assessment": validation["status"], "regeneration": validation.get("regeneration", {})})
            else:
                refactored_code, refactored_review, validation = retry_if_needed(mcp_client.call_tool, code, original_review, refactored_code, refactored_review, validation)
        except Exception:
            return jsonify({"type": "error", "message": "Refactor generation or assessment failed."}), 502
        return jsonify({
            "type": "refactor_assessment",
            "original_code": code,
            "refactored_code": refactored_code,
            "original_review": original_review,
            "refactored_review": refactored_review,
            "original_score": validation["original_score"],
            "refactored_score": validation["refactored_score"],
            "score_delta": validation["score_delta"],
            "validation": validation,
        })


    # =================================================
    # HISTORY
    # =================================================

    @app.route("/history")
    def history():
        return jsonify(
            get_recent_reviews()
        )

        # =================================================
    # EXPORT JSON
    # =================================================

    from io import BytesIO
    from tools.exporter import FORMATS

    def download_report(format, result, metadata=None):
        if format not in FORMATS:
            return jsonify({"error": "Unsupported export format"}), 404
        mime, extension = FORMATS[format]
        try:
            content = {"json": export_json, "markdown": export_markdown, "pdf": export_pdf}[format](result, metadata)
        except (ValueError, TypeError, RecursionError):
            return jsonify({"error": "Invalid report data"}), 400
        return send_file(BytesIO(content), mimetype=mime, as_attachment=True,
                         download_name=f"engineering-report.{extension}", max_age=0)

    @app.route("/export/<format>", methods=["POST"])
    def export_current(format):
        if request.content_length and request.content_length > 2_000_000:
            return jsonify({"error": "Report too large"}), 413
        data = request.get_json(silent=True)
        return download_report(format, data)

    @app.route("/export/<format>/<int:review_id>")
    def export_saved(format, review_id):
        review = get_review(review_id)
        if not review:
            return jsonify({"error": "Review not found"}), 404
        return download_report(format, review["result"], {k: review[k] for k in ("id", "created_at", "language", "score")})

    # =================================================
    # START APP
    # =================================================

    if __name__ == "__main__":

        print(
            "STEP 13: about to start Flask server",
            flush=True,
        )

        app.run(
            host="0.0.0.0" if os.getenv("PORT") else "127.0.0.1",
            port=int(os.environ.get("PORT", 5000)),
            debug=False,
            use_reloader=False,
            )

except Exception as e:

    print(
        f"CRASH: {type(e).__name__}: {e}",
        flush=True,
    )

    import traceback

    traceback.print_exc()
    raise

 