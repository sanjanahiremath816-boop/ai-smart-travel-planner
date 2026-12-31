document.addEventListener("DOMContentLoaded", function () {

    // TRIP PLANNER
    const tripForm = document.getElementById("tripForm");
    const tripResult = document.getElementById("tripResult");

    if (tripForm) {

        tripForm.addEventListener("submit", async function (event) {

            event.preventDefault();

            const destination = document.getElementById("destination").value.trim();
            const budget = document.getElementById("budget").value.trim();
            const days = document.getElementById("days").value.trim();
            const interest = document.getElementById("interest").value.trim();

            if (!destination || !budget || !days) {
                alert("Please fill in all required fields.");
                return;
            }

            const button = tripForm.querySelector("button[type='submit']");

            tripResult.textContent = "Preparing your travel itinerary...";

            if (button) button.disabled = true;

            try {

                const response = await fetch("/generate-trip", {

                    method: "POST",

                    headers: {
                        "Content-Type": "application/json"
                    },

                    body: JSON.stringify({
                        destination,
                        budget,
                        days,
                        interest
                    })

                });

                const data = await response.json();

                if (!response.ok) {
                    throw new Error(data.error || "Trip generation failed.");
                }

                // Convert AI Markdown response into formatted HTML
let formattedResult = data.result;

// Convert escaped newlines into actual newlines
formattedResult = formattedResult.replace(/\\n/g, "\n");

// Render Markdown
tripResult.innerHTML = DOMPurify.sanitize(
    marked.parse(formattedResult)
);

            } catch (error) {

                tripResult.textContent = "Error: " + error.message;

            } finally {

                if (button) button.disabled = false;

            }

        });

    }


    // CHATBOT ELEMENTS

    const chatInput = document.getElementById("chatInput");
    const sendBtn = document.getElementById("sendBtn");
    const chatMessages = document.getElementById("chatMessages");

    let chatHistory = [];
    let isSending = false;


    // FORMAT AI RESPONSE

    function formatAIResponse(text) {

        return text

            .replace(/\\r\\n|\\n/g, "\n")

            .replace(/\\u([0-9a-fA-F]{4})/g, function(match, code) {
                return String.fromCharCode(parseInt(code, 16));
            })

            .replace(/\\"/g, '"')

            .replace(/\\'/g, "'")

            .replace(/\*\*(.*?)\*\*/g, "$1")

            .replace(/^#{1,6}\s*/gm, "")

            .replace(/^---+$/gm, "")

            .trim();

    }


    // ADD MESSAGE

    function addMessage(message, sender) {

        const element = document.createElement("div");

        element.className =
            sender === "user" ? "user-message" : "bot-message";

        element.textContent = message;

        chatMessages.appendChild(element);

        chatMessages.scrollTop = chatMessages.scrollHeight;

        return element;

    }


    // SEND MESSAGE

    async function sendMessage() {

        const message = chatInput.value.trim();

        if (!message || isSending) return;

        isSending = true;

        sendBtn.disabled = true;

        addMessage(message, "user");

        chatInput.value = "";

        const loadingMessage = addMessage(
            "TravelMate is thinking...",
            "bot"
        );

        try {

            const response = await fetch("/chat", {

                method: "POST",

                headers: {
                    "Content-Type": "application/json"
                },

                body: JSON.stringify({
                    message: message,
                    history: chatHistory
                })

            });


            if (!response.ok) {

                const data = await response.json();

                throw new Error(data.error || "Chat failed.");

            }


            if (!response.body) {

                throw new Error("Streaming is not supported.");

            }


            const reader = response.body.getReader();

            const decoder = new TextDecoder();

            let reply = "";

            loadingMessage.textContent = "";


            while (true) {

                const result = await reader.read();

                if (result.done) break;

                reply += decoder.decode(result.value, {
                    stream: true
                });

                loadingMessage.textContent =
                    formatAIResponse(reply);

                chatMessages.scrollTop =
                    chatMessages.scrollHeight;

            }


            reply += decoder.decode();

            const formattedReply = formatAIResponse(reply);

            loadingMessage.textContent =
                formattedReply || "No response received.";


            // SAVE CHAT HISTORY

            chatHistory.push(
                {
                    role: "user",
                    content: message
                },
                {
                    role: "assistant",
                    content: formattedReply
                }
            );

            chatHistory = chatHistory.slice(-8);


        } catch (error) {

            loadingMessage.textContent =
                "Error: " + error.message;

            console.error("Chatbot error:", error);

        } finally {

            isSending = false;

            sendBtn.disabled = false;

            chatInput.focus();

            chatMessages.scrollTop =
                chatMessages.scrollHeight;

        }

    }


    // BUTTON EVENT

    if (sendBtn && chatInput && chatMessages) {

        sendBtn.addEventListener("click", sendMessage);

        chatInput.addEventListener("keydown", function(event) {

            if (event.key === "Enter") {

                event.preventDefault();

                sendMessage();

            }

        });

    }

});