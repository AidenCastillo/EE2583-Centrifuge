from flask import Flask, render_template

# Initialize the Flask application
app = Flask(__name__)

# Define the route for the homepage
@app.route('/')
def home():
    # Render and return the HTML file from the templates folder
    return render_template('index.html')

# Run the server locally
if __name__ == '__main__':
    # debug=True automatically reloads the server when you change your code
    app.run(debug=True)
