import java.io.IOException;
import java.nio.file.*;
import java.util.stream.Stream;
import java.io.BufferedWriter;
import java.io.FileWriter;
import java.util.List;

public class CodeConsolidator {

    public static void main(String[] args) {
        Path currentDir = Paths.get("").toAbsolutePath();
        Path outputFile = currentDir.resolve("Codes.txt");
        String currentFileName = "CodeConsolidator.java"; 

        try (BufferedWriter writer = new BufferedWriter(new FileWriter(outputFile.toFile()))) {
            
            try (Stream<Path> paths = Files.list(currentDir)) {
                paths.filter(Files::isRegularFile)
                     .filter(path -> path.toString().endsWith(".java"))
                     .filter(path -> !path.getFileName().toString().equals(currentFileName))
                     .filter(path -> !path.getFileName().toString().equals("Codes.txt"))
                     .forEach(path -> {
                         try {
                             String fileName = path.getFileName().toString();
                             
                             // FIX FOR JAVA 8:
                             // Read all lines and join them with system line separators
                             List<String> lines = Files.readAllLines(path);
                             String content = String.join(System.lineSeparator(), lines);

                             writer.write("# ------------------------------------\n");
                             writer.write("# " + fileName + "\n");
                             writer.write("# ------------------------------------\n\n");
                             writer.write(content);
                             writer.write("\n\n# End of File --------------------------\n\n");

                             System.out.println("Added: " + fileName);
                         } catch (IOException e) {
                             System.err.println("Could not read file " + path + ": " + e.getMessage());
                         }
                     });
            }
            System.out.println("\nSuccessfully consolidated into Codes.txt"+outputFile);
        } catch (IOException e) {
            System.err.println("Error writing to Codes.txt: " + e.getMessage());
        }
    }
}